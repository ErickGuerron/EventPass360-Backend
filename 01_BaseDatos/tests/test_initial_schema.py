"""Pruebas del esquema inicial sin conectar a ninguna base (modo offline de Alembic).

Verifican el historial (único head) y que el SQL generado contiene las restricciones de la
especificación. La verificación contra PostgreSQL real (upgrade, datos, concurrencia) requiere
una base desechable y queda fuera de estas pruebas unitarias.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
OFFLINE_URL = "postgresql+psycopg://offline:unused@localhost/offline"


@pytest.fixture
def alembic_config(monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setenv("MIGRATION_DATABASE_URL", OFFLINE_URL)
    return Config(str(ALEMBIC_INI))


def _upgrade_sql(config: Config) -> str:
    buffer = io.StringIO()
    config.output_buffer = buffer
    command.upgrade(config, "base:head", sql=True)
    return buffer.getvalue()


def test_historial_tiene_un_unico_head(alembic_config: Config) -> None:
    heads = ScriptDirectory.from_config(alembic_config).get_heads()

    assert heads == ["0002_fix_promociones_exclusion"]


def test_correccion_0002_reemplaza_la_exclusion_de_promociones(alembic_config: Config) -> None:
    sql = _upgrade_sql(alembic_config)

    assert "DROP CONSTRAINT IF EXISTS ex_promociones_rangos_activos_sin_solape" in sql
    assert "int8range(cantidad_min::bigint, cantidad_max::bigint + 1, '[)')" in sql


@pytest.mark.parametrize(
    "fragmento",
    [
        "CREATE TABLE eventpass.roles (",
        "CREATE TABLE eventpass.usuarios (",
        "CREATE TABLE eventpass.categorias (",
        "CREATE TABLE eventpass.eventos (",
        "CREATE TABLE eventpass.tipos_entrada (",
        "CREATE TABLE eventpass.promociones (",
        "CREATE TABLE eventpass.compras (",
        "CREATE TABLE eventpass.detalle_compra (",
        "CREATE TABLE eventpass.facturas (",
        "CONSTRAINT uq_usuarios_correo UNIQUE (correo)",
        "CONSTRAINT uq_tipos_entrada_evento_tipo UNIQUE (evento_id, tipo)",
        "CONSTRAINT uq_compras_usuario_solicitud UNIQUE (usuario_id, solicitud_id)",
        "CONSTRAINT uq_facturas_compra UNIQUE (compra_id)",
        "CONSTRAINT ck_tipos_entrada_stock_no_negativo CHECK (stock >= 0)",
        "CONSTRAINT ck_tipos_entrada_precio_no_negativo CHECK (precio >= 0)",
        "CONSTRAINT ck_promociones_porcentaje CHECK (porcentaje >= 0 AND porcentaje <= 100)",
        "ex_promociones_rangos_activos_sin_solape",
        "EXCLUDE USING gist",
        "CREATE SEQUENCE eventpass.factura_numero_seq",
    ],
)
def test_sql_contiene_restriccion_requerida(alembic_config: Config, fragmento: str) -> None:
    assert fragmento in _upgrade_sql(alembic_config)


def test_montos_usan_numeric_no_float(alembic_config: Config) -> None:
    sql = _upgrade_sql(alembic_config)

    assert "precio NUMERIC(12, 2) NOT NULL" in sql
    assert "total NUMERIC(12, 2) NOT NULL" in sql
    assert "FLOAT" not in sql.upper()


def test_downgrade_elimina_todas_las_tablas(alembic_config: Config) -> None:
    buffer = io.StringIO()
    alembic_config.output_buffer = buffer
    command.downgrade(alembic_config, "head:base", sql=True)
    sql = buffer.getvalue()

    for tabla in ("roles", "usuarios", "compras", "facturas", "promociones"):
        assert f"DROP TABLE eventpass.{tabla}" in sql
