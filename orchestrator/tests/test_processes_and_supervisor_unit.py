"""Identidad de procesos, terminación segura y reglas del supervisor sin procesos reales."""

from __future__ import annotations

import socket
import subprocess
import sys
from pathlib import Path

import pytest

from orchestrator import processes
from orchestrator.processes import CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW, hidden_console_kwargs
from orchestrator.services import ServiceDef
from orchestrator.state import Paths, ServiceRecord
from orchestrator.supervisor import Supervisor, derive_state
from orchestrator.tests.conftest import free_port
from orchestrator.tests.process_guard import kill_tree


def _plain_python() -> str:
    """Intérprete sin lanzador: en un venv de Windows sys.executable pasa por un lanzador,
    y matar el lanzador dejaría vivo al intérprete que duerme."""
    if processes.uses_venv_launcher():
        return str(Path(sys.base_prefix) / "python.exe")
    return sys.executable


def _sleeper() -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [_plain_python(), "-c", "import time; time.sleep(60)"],
        stdin=subprocess.DEVNULL,
        **hidden_console_kwargs(),
    )


@pytest.mark.skipif(
    not processes.uses_venv_launcher(),
    reason="Solo aplica con lanzador de venv (Windows); sin venv el PID es el propio proceso",
)
def test_resolve_worker_returns_the_real_interpreter_under_a_launcher() -> None:
    """El venv de Windows lanza un intérprete hijo: el PID real es ese hijo, no el lanzador."""
    parent_code = (
        "import subprocess, sys, time\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],"
        " stdin=subprocess.DEVNULL)\n"
        "time.sleep(60)\n"
    )
    launcher = subprocess.Popen(
        [sys.executable, "-c", parent_code], stdin=subprocess.DEVNULL, **hidden_console_kwargs()
    )
    try:
        worker = processes.resolve_worker(launcher.pid, timeout=10.0)

        assert worker != launcher.pid
        assert worker in processes.child_pids(launcher.pid)
        assert processes.identity_of(worker) is not None
    finally:
        kill_tree(launcher.pid)
        launcher.wait(timeout=10)


def test_resolve_worker_is_the_pid_itself_without_a_launcher() -> None:
    if sys.platform == "win32" and processes.uses_venv_launcher():
        return
    proc = _sleeper()
    try:
        assert processes.resolve_worker(proc.pid, timeout=0.5) == proc.pid
    finally:
        proc.kill()
        proc.wait()


def test_hidden_console_flags_by_platform() -> None:
    kwargs = hidden_console_kwargs()

    if sys.platform == "win32":
        flags = kwargs["creationflags"]
        assert flags & CREATE_NO_WINDOW
        assert flags & CREATE_NEW_PROCESS_GROUP
    else:
        assert kwargs == {}


def test_every_subprocess_call_in_orchestrator_uses_the_hidden_console_helper() -> None:
    import ast

    package = Path(__file__).resolve().parents[1]
    offenders: list[str] = []
    for source in package.rglob("*.py"):
        if source.name == "processes.py" and source.parent == package:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not _is_spawn(node):
                continue
            keywords = {kw.arg for kw in node.keywords if kw.arg}
            helper_spread = any(kw.arg is None and _calls_helper(kw.value) for kw in node.keywords)
            if "stdin" not in keywords or not helper_spread:
                offenders.append(f"{source.relative_to(package)}:{node.lineno}")

    assert offenders == []


def _is_spawn(node: object) -> bool:
    import ast

    assert isinstance(node, ast.Call)
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr in ("Popen", "run", "call", "check_output"):
        return isinstance(func.value, ast.Name) and func.value.id == "subprocess"
    return isinstance(func, ast.Name) and func.id == "Popen"


def _calls_helper(value: object) -> bool:
    import ast

    if not isinstance(value, ast.Call):
        return False
    func = value.func
    name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
    return name == "hidden_console_kwargs"


def test_identity_is_stable_for_a_live_process_and_none_after_exit() -> None:
    proc = _sleeper()
    try:
        identity = processes.identity_of(proc.pid)
        assert identity is not None
        assert processes.identity_of(proc.pid) == identity
        assert processes.is_alive(proc.pid, identity)
    finally:
        proc.kill()
        proc.wait()

    assert processes.identity_of(proc.pid) is None


def test_process_with_a_different_identity_is_never_signalled() -> None:
    proc = _sleeper()
    try:
        result = processes.terminate(proc.pid, "identidad-distinta", None, grace=0.5, kill_wait=0.5)

        assert result == "identity_mismatch"
        assert proc.poll() is None
    finally:
        proc.kill()
        proc.wait()


def test_terminate_stops_a_process_whose_identity_matches() -> None:
    proc = _sleeper()
    identity = processes.identity_of(proc.pid)

    result = processes.terminate(proc.pid, identity, None, grace=5.0, kill_wait=5.0)

    assert result in ("terminated", "killed")
    proc.wait(timeout=10)
    assert not processes.is_alive(proc.pid, identity)


def test_no_command_in_the_orchestrator_uses_a_shell() -> None:
    import ast

    package = Path(__file__).resolve().parents[1]
    offenders: list[str] = []
    for source in package.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg == "shell" and getattr(keyword.value, "value", None) is True:
                        offenders.append(f"{source.name}:{node.lineno}")

    assert offenders == []


SERVICE = ServiceDef(
    name="eventos",
    folder="04_API_Eventos",
    entry=("app.py",),
    host_var="EVENTOS_HOST",
    port_var="EVENTOS_PORT",
    default_port=5002,
    forward=("EVENTOS_HOST", "EVENTOS_PORT", "LOG_LEVEL"),
)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def __call__(self, args, cwd, env, log_path):  # type: ignore[no-untyped-def]
        self.calls.append(dict(env))
        raise RuntimeError("lanzamiento simulado")


def test_busy_port_is_an_error_and_nothing_is_launched(root: Path) -> None:
    busy = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    busy.bind(("127.0.0.1", 0))
    busy.listen()
    port = busy.getsockname()[1]
    recorder = _Recorder()
    env = {"EVENTOS_PORT": str(port), "EVENTOS_HOST": "127.0.0.1", "LOG_LEVEL": "INFO"}
    supervisor = Supervisor(
        Paths(root),
        [SERVICE],
        env_loader=lambda: env,
        launcher=recorder,
        ready_timeout=0.5,
    )
    try:
        outcome = supervisor.start("eventos")
    finally:
        busy.close()

    assert outcome.ok is False
    assert "ocupado" in outcome.detail
    assert recorder.calls == []


def test_start_hands_the_launcher_only_the_mapped_environment(root: Path) -> None:
    recorder = _Recorder()
    env = {
        "EVENTOS_PORT": str(free_port()),
        "EVENTOS_HOST": "127.0.0.1",
        "LOG_LEVEL": "INFO",
        "JWT_PRIVATE_KEY": "NO-DEBE-LLEGAR",
    }
    supervisor = Supervisor(
        Paths(root), [SERVICE], env_loader=lambda: env, launcher=recorder, ready_timeout=0.5
    )

    supervisor.start("eventos")

    assert len(recorder.calls) == 1
    passed = recorder.calls[0]
    assert passed["EVENTOS_PORT"] == env["EVENTOS_PORT"]
    assert "JWT_PRIVATE_KEY" not in passed
    assert "NO-DEBE-LLEGAR" not in passed.values()


@pytest.mark.parametrize(
    ("record", "alive", "ready", "now", "expected"),
    [
        (ServiceRecord(name="a"), False, None, 0.0, "detenido"),
        (ServiceRecord(name="a", deliberate_stop=False), False, None, 0.0, "error"),
        (ServiceRecord(name="a", last_error="puerto ocupado"), False, None, 0.0, "error"),
        (ServiceRecord(name="a", deliberate_stop=False), True, 200, 0.0, "listo"),
        (ServiceRecord(name="a", ready_deadline=10.0), True, 503, 5.0, "iniciando"),
        (ServiceRecord(name="a", ready_deadline=10.0), True, 503, 20.0, "degradado"),
        (ServiceRecord(name="a", last_error="no listo"), True, 503, 5.0, "error"),
    ],
)
def test_state_derivation_distinguishes_the_five_states(
    record: ServiceRecord, alive: bool, ready: int | None, now: float, expected: str
) -> None:
    assert derive_state(record, alive=alive, ready=ready, now=now) == expected


def test_monitor_records_unexpected_exit_and_never_restarts(root: Path) -> None:
    recorder = _Recorder()
    supervisor = Supervisor(Paths(root), [SERVICE], env_loader=dict, launcher=recorder)
    supervisor.records["eventos"] = ServiceRecord(
        name="eventos",
        pid=999_999,
        identity="inexistente",
        deliberate_stop=False,
    )

    supervisor.check_exits()

    assert recorder.calls == []
    assert supervisor.records["eventos"].last_error is not None


def test_monitor_ignores_a_deliberate_stop(root: Path) -> None:
    recorder = _Recorder()
    supervisor = Supervisor(Paths(root), [SERVICE], env_loader=dict, launcher=recorder)
    supervisor.records["eventos"] = ServiceRecord(
        name="eventos", pid=999_999, identity="inexistente", deliberate_stop=True
    )

    supervisor.check_exits()

    assert recorder.calls == []
    assert supervisor.records["eventos"].last_error is None
