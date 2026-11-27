"""Guardián de procesos de prueba: cada raíz temporal se registra y no debe dejar procesos vivos.

Los procesos se localizan por el estado de su propia raíz y se terminan solo si su identidad
de inicio coincide con la registrada (mismo criterio que el orquestador).
"""

from __future__ import annotations

from pathlib import Path

from orchestrator import processes
from orchestrator.state import Paths, StateError, read_state

_TRACKED: list[Path] = []


def track(root: Path) -> None:
    resolved = root.resolve()
    if resolved not in _TRACKED:
        _TRACKED.append(resolved)


def tracked_roots() -> list[Path]:
    return list(_TRACKED)


def live_processes(root: Path) -> list[tuple[str, int, str | None]]:
    """Supervisor y servicios de ``root`` que siguen vivos con la identidad registrada."""
    try:
        supervisor, services = read_state(Paths(root))
    except StateError:
        return [("estado-ilegible", -1, None)]
    found: list[tuple[str, int, str | None]] = []
    if supervisor.pid is not None and processes.is_alive(supervisor.pid, supervisor.identity):
        found.append(("supervisor", supervisor.pid, supervisor.identity))
    for name, record in services.items():
        if record.pid is not None and processes.is_alive(record.pid, record.identity):
            found.append((name, record.pid, record.identity))
    return found


def descendant_pids(pid: int) -> list[int]:
    """Todos los descendientes de ``pid`` (hijos, nietos...). Calcularlo antes de terminar nada."""
    found: list[int] = []
    pending = [pid]
    while pending:
        for child in processes.child_pids(pending.pop()):
            found.append(child)
            pending.append(child)
    return found


def kill_tree(pid: int) -> None:
    """Termina el árbol de ``pid`` (descendientes primero), cada uno con verificación de
    identidad."""
    tree = [*reversed(descendant_pids(pid)), pid]
    for member in tree:
        processes.terminate(member, processes.identity_of(member), None, grace=1.0, kill_wait=2.0)


def terminate_leftovers(root: Path) -> list[tuple[str, int, str | None]]:
    """Termina lo que siga vivo en ``root`` y devuelve lo que aún quede (debe ser vacío)."""
    for _name, pid, identity in live_processes(root):
        if pid > 0:
            processes.terminate(pid, identity, None, grace=2.0, kill_wait=3.0)
    return live_processes(root)
