"""Integración con seis procesos falsos reales: up, status, health, stop, restart, down
(CP-21..CP-28).

CP-23, CP-24 y CP-27 dependen del comportamiento de cada API y no se prueban aquí.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import signal
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from orchestrator.cli import main
from orchestrator.processes import is_alive
from orchestrator.services import START_ORDER
from orchestrator.state import FileLock, Paths, read_state
from orchestrator.tests.conftest import free_port
from orchestrator.tests.process_guard import terminate_leftovers, track

FAKES = "orchestrator.tests.fakes:fake_services"
PID_PATTERN = re.compile(r"pid=(\d+)")


def _write_env(root: Path, ports: dict[str, int]) -> None:
    lines = []
    for name in START_ORDER:
        prefix = name.upper()
        lines.append(f"{prefix}_HOST=127.0.0.1")
        lines.append(f"{prefix}_PORT={ports[name]}")
    (root / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run(root: Path, *args: str) -> tuple[int, str]:
    out = io.StringIO()
    code = main(["--root", str(root), "--services", FAKES, *args], out=out)
    return code, out.getvalue()


def _line_for(output: str, service: str) -> str:
    for line in output.splitlines():
        if line.split()[:1] == [service] or line.startswith(f"{service}:"):
            return line
    raise AssertionError(f"sin línea para {service} en:\n{output}")


@pytest.fixture
def cluster(root: Path):  # type: ignore[no-untyped-def]
    """Clúster de prueba: al terminar (aunque la prueba falle) se detiene todo lo que arrancó."""
    track(root)
    ports = {name: free_port() for name in START_ORDER}
    _write_env(root, ports)
    try:
        yield root, ports
    finally:
        with contextlib.suppress(Exception):
            _run(root, "down")
        terminate_leftovers(root)


def test_up_status_health_and_down_leave_no_children(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster

    code, out = _run(root, "up")
    assert code == 0, out
    for name in START_ORDER:
        assert "listo" in _line_for(out, name), out

    code, status = _run(root, "status")
    assert code == 0
    pids = PID_PATTERN.findall(status)
    assert len(pids) == len(START_ORDER)
    assert len(set(pids)) == len(START_ORDER)

    code, health = _run(root, "health")
    assert code == 0
    assert health.count("ready=200") == len(START_ORDER)

    _, services = read_state(Paths(root))
    code, out = _run(root, "down")
    assert code == 0, out
    for record in services.values():
        assert not is_alive(record.pid, record.identity)
    assert FileLock(Paths(root).supervisor_lock).try_acquire()


def test_status_without_supervisor_reports_stopped(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster

    code, out = _run(root, "status")

    assert code == 0
    assert "supervisor: detenido" in out
    for name in START_ORDER:
        assert "detenido" in _line_for(out, name)


def test_stop_and_start_touch_only_the_requested_service(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    _, before = read_state(Paths(root))

    code, out = _run(root, "stop", "eventos")
    assert code == 0, out
    assert "detenido" in _line_for(out, "eventos")
    _, status = _run(root, "status")
    assert "detenido" in _line_for(status, "eventos")
    assert "listo" in _line_for(status, "compras")

    code, out = _run(root, "start", "eventos")
    assert code == 0, out
    assert "listo" in _line_for(out, "eventos")

    _, after = read_state(Paths(root))
    assert after["compras"].pid == before["compras"].pid
    assert after["eventos"].pid != before["eventos"].pid
    _run(root, "down")


def test_stopped_service_is_not_restarted_automatically(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    _run(root, "stop", "eventos")

    time.sleep(2.5)

    _, status = _run(root, "status")
    assert "detenido" in _line_for(status, "eventos")
    _, services = read_state(Paths(root))
    assert not is_alive(services["eventos"].pid, services["eventos"].identity)
    _run(root, "down")


def test_restart_recovers_readiness_of_one_service(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    _, before = read_state(Paths(root))

    code, out = _run(root, "restart", "compras")

    assert code == 0, out
    assert "listo" in _line_for(out, "compras")
    _, after = read_state(Paths(root))
    assert after["eventos"].pid == before["eventos"].pid
    _run(root, "down")


def test_second_up_does_not_duplicate_services(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    _, first = read_state(Paths(root))

    code, out = _run(root, "up")

    assert code == 0
    assert "no se duplica" in out
    _, second = read_state(Paths(root))
    for name in START_ORDER:
        assert second[name].pid == first[name].pid
    _run(root, "down")


def test_foreign_process_on_a_port_is_reported_and_never_killed(cluster) -> None:  # type: ignore[no-untyped-def]

    root, ports = cluster
    foreign = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    foreign.bind(("127.0.0.1", ports["promociones"]))
    foreign.listen()
    try:
        code, out = _run(root, "up")

        assert code == 1
        assert "error" in _line_for(out, "promociones")
        assert "ocupado" in _line_for(out, "promociones")
        assert "listo" in _line_for(out, "eventos")
        assert foreign.getsockname()[1] == ports["promociones"]
    finally:
        foreign.close()
        _run(root, "down")


def test_unexpected_crash_is_recorded_and_not_restarted(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    _, services = read_state(Paths(root))
    victim = services["eventos"].pid

    os.kill(victim, signal.SIGTERM)

    deadline = time.monotonic() + 15
    status = ""
    while time.monotonic() < deadline:
        _, status = _run(root, "status")
        if "error" in _line_for(status, "eventos"):
            break
        time.sleep(0.5)
    assert "error" in _line_for(status, "eventos")
    time.sleep(2.0)
    _, after = read_state(Paths(root))
    assert not is_alive(after["eventos"].pid, after["eventos"].identity)
    _run(root, "down")


def test_control_channel_requires_the_token(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")
    supervisor, _ = read_state(Paths(root))
    url = f"http://127.0.0.1:{supervisor.control_port}/v1/status"

    with pytest.raises(urllib.error.HTTPError) as no_token:
        urllib.request.urlopen(url, timeout=5)
    assert no_token.value.code == 401

    wrong = urllib.request.Request(url, headers={"Authorization": "Bearer incorrecto"})
    with pytest.raises(urllib.error.HTTPError) as bad_token:
        urllib.request.urlopen(wrong, timeout=5)
    assert bad_token.value.code == 401

    right = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {supervisor.control_token}"}
    )
    with urllib.request.urlopen(right, timeout=5) as response:
        body = json.loads(response.read())
    assert "services" in body
    _run(root, "down")


def test_each_service_writes_its_own_log_file(cluster) -> None:  # type: ignore[no-untyped-def]
    root, _ports = cluster
    _run(root, "up")

    for name in START_ORDER:
        assert (Paths(root).logs_dir / f"{name}.log").exists()
    code, out = _run(root, "logs", "eventos", "--lines", "5")
    assert code == 0, out
    _run(root, "down")
