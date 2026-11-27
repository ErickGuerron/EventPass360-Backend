"""Lectura del .env raíz y construcción del entorno mínimo de cada proceso."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

from orchestrator.services import ServiceDef

ENV_FILE_NAME = ".env"
_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
_WINDOWS_SYSTEM_KEYS = ("SYSTEMROOT", "PATH", "TEMP", "TMP")
_POSIX_SYSTEM_KEYS = ("PATH", "HOME")


class ConfigError(RuntimeError):
    """Configuración del .env ausente o inválida. Los mensajes nunca muestran valores."""


def parse_env_file(text: str) -> dict[str, str]:
    """Parsea KEY=VALUE. Ignora comentarios y líneas vacías; rechaza claves duplicadas."""
    values: dict[str, str] = {}
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"línea {number} del .env no tiene formato CLAVE=VALOR")
        key, _, value = line.partition("=")
        key = key.strip()
        if not _KEY_PATTERN.match(key):
            raise ConfigError(f"línea {number} del .env tiene un nombre de variable inválido")
        if key in values:
            raise ConfigError(f"la variable {key} está repetida en el .env")
        values[key] = _unquote(value.strip())
    return values


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def load_root_env(path: Path) -> dict[str, str]:
    """Lee el .env raíz. Sin archivo, la configuración está vacía (los procesos usan sus
    valores)."""
    if not path.exists():
        return {}
    return parse_env_file(path.read_text(encoding="utf-8"))


def minimal_system_env(
    system_env: Mapping[str, str], platform: str | None = None
) -> dict[str, str]:
    """Solo las variables del sistema imprescindibles para que Python arranque."""
    current = sys.platform if platform is None else platform
    keys = _WINDOWS_SYSTEM_KEYS if current == "win32" else _POSIX_SYSTEM_KEYS
    return {key: system_env[key] for key in keys if key in system_env}


def build_child_env(
    service: ServiceDef,
    root_env: Mapping[str, str],
    system_env: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> dict[str, str]:
    """Entorno de un proceso: sus variables del mapeo, nada más, y las mínimas del sistema."""
    source = os.environ if system_env is None else system_env
    env = minimal_system_env(source, platform)
    env["PYTHONUNBUFFERED"] = "1"
    for key in service.forward:
        value = root_env.get(key, "")
        if value:
            env[key] = value
    for child_key, root_key in service.aliases:
        value = root_env.get(root_key, "")
        if value:
            env[child_key] = value
    for key in service.required:
        if not root_env.get(key, ""):
            raise ConfigError(f"{service.name}: falta {key} en el .env raíz")
    return env
