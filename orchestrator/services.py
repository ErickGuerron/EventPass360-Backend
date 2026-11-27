"""Definición de los seis procesos gestionados y de qué variables recibe cada uno.

El reparto se verificó contra el código de cada servicio (bootstrap.py, settings.py,
eventpass_common/config.py). Un proceso solo recibe las claves listadas aquí.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

START_ORDER: tuple[str, ...] = (
    "eventos",
    "promociones",
    "usuarios",
    "facturacion",
    "compras",
    "gateway",
)
DEFAULT_PORTS: dict[str, int] = {
    "gateway": 3000,
    "compras": 5000,
    "usuarios": 5001,
    "eventos": 5002,
    "promociones": 5003,
    "facturacion": 5004,
}
DEFAULT_SERVICES_SPEC = "orchestrator.services:default_services"


@dataclass(frozen=True)
class ServiceDef:
    """Un proceso gestionado.

    ``forward`` copia variables del .env raíz con el mismo nombre. ``aliases`` entrega una
    variable raíz con otro nombre en el proceso, p. ej. ``EVENTOS_DATABASE_URL`` como
    ``DATABASE_URL``. ``required`` son claves raíz sin las cuales el proceso no debe arrancar.
    """

    name: str
    folder: str
    entry: tuple[str, ...]
    host_var: str
    port_var: str
    default_port: int
    forward: tuple[str, ...] = ()
    aliases: tuple[tuple[str, str], ...] = ()
    required: tuple[str, ...] = ()

    def folder_path(self, root: Path) -> Path:
        return root / self.folder

    def host(self, root_env: dict[str, str]) -> str:
        return root_env.get(self.host_var, "").strip() or "127.0.0.1"

    def port(self, root_env: dict[str, str]) -> int:
        raw = root_env.get(self.port_var, "").strip()
        return int(raw) if raw else self.default_port


def _api(name: str, folder: str, default_port: int, **extra: object) -> ServiceDef:
    prefix = name.upper()
    return ServiceDef(
        name=name,
        folder=folder,
        entry=("app.py",),
        host_var=f"{prefix}_HOST",
        port_var=f"{prefix}_PORT",
        default_port=default_port,
        forward=(f"{prefix}_HOST", f"{prefix}_PORT", "LOG_LEVEL", *extra.get("forward", ())),
        aliases=tuple(extra.get("aliases", ())),
        required=tuple(extra.get("required", ())),
    )


JWT_KEYS = ("JWT_PUBLIC_KEY", "JWT_ISSUER", "JWT_AUDIENCE")


def default_services(root: Path | None = None) -> tuple[ServiceDef, ...]:
    """Los seis procesos reales, en orden de arranque. ``root`` se acepta por uniformidad."""
    del root
    return (
        _api(
            "eventos",
            "04_API_Eventos",
            DEFAULT_PORTS["eventos"],
            forward=(*JWT_KEYS, "INTERNAL_SERVICE_TOKEN"),
            aliases=(("DATABASE_URL", "EVENTOS_DATABASE_URL"),),
        ),
        _api(
            "promociones",
            "05_API_Promociones",
            DEFAULT_PORTS["promociones"],
            forward=(*JWT_KEYS, "INTERNAL_SERVICE_TOKEN"),
            aliases=(("DATABASE_URL", "PROMOCIONES_DATABASE_URL"),),
        ),
        _api(
            "usuarios",
            "03_API_Usuarios",
            DEFAULT_PORTS["usuarios"],
            forward=(*JWT_KEYS, "JWT_PRIVATE_KEY"),
            aliases=(("DATABASE_URL", "USUARIOS_DATABASE_URL"),),
            required=("JWT_PRIVATE_KEY", "JWT_ISSUER", "JWT_AUDIENCE"),
        ),
        _api(
            "facturacion",
            "06_API_Facturacion",
            DEFAULT_PORTS["facturacion"],
            forward=(*JWT_KEYS, "INTERNAL_SERVICE_TOKEN"),
            aliases=(("DATABASE_URL", "FACTURACION_DATABASE_URL"),),
        ),
        _api(
            "compras",
            "02_API_Compras",
            DEFAULT_PORTS["compras"],
            forward=(
                *JWT_KEYS,
                "INTERNAL_SERVICE_TOKEN",
                "EVENTOS_BASE_URL",
                "PROMOCIONES_BASE_URL",
            ),
        ),
        _api(
            "gateway",
            "gateway",
            DEFAULT_PORTS["gateway"],
            forward=(
                "COMPRAS_BASE_URL",
                "USUARIOS_BASE_URL",
                "EVENTOS_BASE_URL",
                "PROMOCIONES_BASE_URL",
                "FACTURACION_BASE_URL",
            ),
        ),
    )


def services_by_name(definitions: Sequence[ServiceDef]) -> dict[str, ServiceDef]:
    return {definition.name: definition for definition in definitions}


ServicesFactory = Callable[[Path], tuple[ServiceDef, ...]]


def load_services(spec: str, root: Path) -> tuple[ServiceDef, ...]:
    """Resuelve ``modulo:funcion`` a las definiciones (las pruebas inyectan procesos falsos)."""
    module_name, _, attribute = spec.partition(":")
    factory: ServicesFactory = getattr(importlib.import_module(module_name), attribute)
    return tuple(factory(root))
