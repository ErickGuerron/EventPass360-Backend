"""Fixtures compartidas: directorios temporales fuera del repositorio y puertos libres del
sistema."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

from orchestrator.tests.process_guard import terminate_leftovers, tracked_roots


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Red de seguridad: ninguna raíz de prueba conserva procesos al terminar la sesión."""
    for root in tracked_roots():
        terminate_leftovers(root)


def free_port() -> int:
    """Pide al sistema un puerto libre en loopback."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Raíz simulada del backend, dentro de tmp_path (nunca dentro del worktree)."""
    project = tmp_path / "backend"
    project.mkdir()
    return project
