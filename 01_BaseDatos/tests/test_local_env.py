"""Pruebas del cargador de 01_BaseDatos/.env (sin base de datos ni valores reales)."""

from __future__ import annotations

import sys
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"
sys.path.insert(0, str(MIGRATIONS_DIR))

from local_env import load_local_env, parse_env_lines  # noqa: E402


def test_ignora_comentarios_vacias_y_lineas_invalidas() -> None:
    lineas = ["# comentario", "", "SIN_IGUAL", "CLAVE=valor"]

    assert parse_env_lines(lineas) == {"CLAVE": "valor"}


def test_quita_comillas_y_espacios() -> None:
    lineas = ['A = "uno"', "B='dos'"]

    assert parse_env_lines(lineas) == {"A": "uno", "B": "dos"}


def test_conserva_signos_igual_dentro_del_valor() -> None:
    url = "postgresql+psycopg://u:p@h:5432/db?sslmode=require&x=1"

    assert parse_env_lines([f"MIGRATION_DATABASE_URL={url}"]) == {"MIGRATION_DATABASE_URL": url}


def test_no_sobrescribe_variables_existentes(tmp_path: Path) -> None:
    archivo = tmp_path / ".env"
    archivo.write_text("MIGRATION_DATABASE_URL=desde_archivo\nNUEVA=1\n", encoding="utf-8")
    entorno = {"MIGRATION_DATABASE_URL": "desde_entorno"}

    cargadas = load_local_env(archivo, entorno)

    assert cargadas == 1
    assert entorno == {"MIGRATION_DATABASE_URL": "desde_entorno", "NUEVA": "1"}


def test_archivo_ausente_no_hace_nada(tmp_path: Path) -> None:
    entorno: dict[str, str] = {}

    assert load_local_env(tmp_path / "no_existe.env", entorno) == 0
    assert entorno == {}
