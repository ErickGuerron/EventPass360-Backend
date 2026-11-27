"""Carga opcional de 01_BaseDatos/.env para migraciones locales.

Solo lee el archivo local no versionado (ignorado por git). Nunca sobrescribe una variable
que ya exista en el proceso, de modo que el entorno real siempre tiene prioridad.
No registra valores: solo informa cuántas claves cargó.
"""

from __future__ import annotations

import os
from pathlib import Path

LOCAL_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def parse_env_lines(lines: list[str]) -> dict[str, str]:
    """Interpreta líneas CLAVE=valor; ignora comentarios, vacías y mal formadas."""
    values: dict[str, str] = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key:
            values[key] = value.strip().strip('"').strip("'")
    return values


def load_local_env(path: Path = LOCAL_ENV_FILE, environ: dict[str, str] | None = None) -> int:
    """Copia al entorno las claves de ``path`` no definidas; devuelve cuántas cargó."""
    target = os.environ if environ is None else environ
    if not path.is_file():
        return 0
    loaded = 0
    for key, value in parse_env_lines(path.read_text(encoding="utf-8").splitlines()).items():
        if key not in target:
            target[key] = value
            loaded += 1
    return loaded
