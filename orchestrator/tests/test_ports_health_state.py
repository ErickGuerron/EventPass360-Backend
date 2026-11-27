"""Puertos, sondas HTTP, estado persistente y lock de archivo."""

from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from orchestrator.health import probe_status
from orchestrator.ports import is_port_free
from orchestrator.state import (
    FileLock,
    Paths,
    ServiceRecord,
    StateError,
    SupervisorRecord,
    read_state,
    write_state,
)
from orchestrator.tests.conftest import free_port


def test_free_port_is_reported_free() -> None:
    assert is_port_free("127.0.0.1", free_port())


def test_port_with_a_listener_is_reported_busy() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]

        assert not is_port_free("127.0.0.1", port)


class _Health(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - contrato de BaseHTTPRequestHandler
        code = 200 if self.path == "/health/live" else 503
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_args: object) -> None:
        return


def test_probe_returns_http_status_codes() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Health)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        assert probe_status("127.0.0.1", port, "/health/live", timeout=2.0) == 200
        assert probe_status("127.0.0.1", port, "/health/ready", timeout=2.0) == 503
    finally:
        server.shutdown()
        server.server_close()


def test_probe_of_closed_port_is_none() -> None:
    assert probe_status("127.0.0.1", free_port(), "/health/live", timeout=1.0) is None


def test_state_round_trips_supervisor_and_services(root: Path) -> None:
    paths = Paths(root)
    supervisor = SupervisorRecord(
        pid=123, identity="9", control_port=5555, control_token="token", running=True
    )
    service = ServiceRecord(
        name="eventos",
        pid=456,
        identity="77",
        command=["python", "app.py"],
        host="127.0.0.1",
        port=5002,
        started_at=1.5,
        ready_deadline=None,
        deliberate_stop=False,
        last_error=None,
        exit_code=None,
    )

    write_state(paths, supervisor, {"eventos": service})
    loaded_supervisor, loaded_services = read_state(paths)

    assert loaded_supervisor == supervisor
    assert loaded_services["eventos"] == service


def test_missing_state_is_empty(root: Path) -> None:
    supervisor, services = read_state(Paths(root))

    assert services == {}
    assert supervisor.running is False


def test_corrupt_state_is_reported_not_ignored(root: Path) -> None:
    paths = Paths(root)
    paths.state_dir.mkdir(parents=True)
    paths.state_file.write_text("{no es json", encoding="utf-8")

    with pytest.raises(StateError):
        read_state(paths)


def test_file_lock_is_exclusive_and_releasable(root: Path) -> None:
    path = root / ".orchestrator" / "test.lock"
    first = FileLock(path)
    second = FileLock(path)

    assert first.try_acquire()
    assert not second.try_acquire()
    first.release()
    assert second.try_acquire()
    second.release()
