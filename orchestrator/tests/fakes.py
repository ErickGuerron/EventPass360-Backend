"""Definiciones de servicios falsos para pruebas de integración con procesos reales."""

from __future__ import annotations

from pathlib import Path

from orchestrator.services import DEFAULT_PORTS, START_ORDER, ServiceDef

FAKE_SCRIPT = Path(__file__).with_name("fake_service.py")


def fake_services(root: Path) -> tuple[ServiceDef, ...]:
    """Seis procesos falsos con las mismas claves de entorno que los reales (host y puerto)."""
    definitions = []
    for name in START_ORDER:
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "ready.flag").touch()
        prefix = name.upper()
        definitions.append(
            ServiceDef(
                name=name,
                folder=name,
                entry=(str(FAKE_SCRIPT), name),
                host_var=f"{prefix}_HOST",
                port_var=f"{prefix}_PORT",
                default_port=DEFAULT_PORTS[name],
                forward=(f"{prefix}_HOST", f"{prefix}_PORT", "LOG_LEVEL"),
            )
        )
    return tuple(definitions)
