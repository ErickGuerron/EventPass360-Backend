"""Comprobación final: tras la suite, ninguna raíz temporal de prueba conserva procesos vivos.

Se llama test_zz_* para ejecutarse el último del paquete. La red de seguridad de conftest
(pytest_sessionfinish) termina lo que quede, pero esta prueba lo deja reportado como fallo.
"""

from __future__ import annotations

from orchestrator.tests.process_guard import live_processes, tracked_roots


def test_no_process_remains_for_any_test_root() -> None:
    leftovers = {str(root): live_processes(root) for root in tracked_roots()}

    assert {root: found for root, found in leftovers.items() if found} == {}
