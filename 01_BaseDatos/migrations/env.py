"""Entorno de Alembic: fuente única de migraciones, esquema explícito y bloqueo de concurrencia.

No llama a create_all ni se ejecuta desde los servicios; solo lo invoca el comando de migración.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.engine import Connection

sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_env import load_local_env  # noqa: E402

APP_SCHEMA = "eventpass"
MIGRATION_URL_ENV = "MIGRATION_DATABASE_URL"
MIGRATION_LOCK_KEY = "eventpass_schema_migrations"
_REQUIRED_DRIVER_PREFIX = "postgresql+psycopg://"

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

load_local_env()


def load_target_metadata():
    """Devuelve la MetaData de los modelos propietarios importados sin efectos secundarios.

    Los modelos aún no existen en esta iteración: se devuelve None y la revisión inicial
    se escribirá a mano o con autogenerate tras añadirlos.
    """
    return None


def get_migration_url() -> str:
    url = os.environ.get(MIGRATION_URL_ENV, "").strip()
    if not url:
        raise RuntimeError(
            f"{MIGRATION_URL_ENV} no está definida en la sesión actual. "
            'En PowerShell use: $env:MIGRATION_DATABASE_URL = "postgresql+psycopg://..."'
        )
    if not url.startswith(_REQUIRED_DRIVER_PREFIX):
        raise RuntimeError(f"{MIGRATION_URL_ENV} debe usar el driver postgresql+psycopg://")
    return url


def include_object(obj, name, type_, reflected, compare_to):
    """Limita autogenerate al esquema de la aplicación y excluye la tabla de versión ajena."""
    if type_ == "table" and name == "alembic_version":
        return False
    if type_ == "table" and getattr(obj, "schema", None) not in (None, APP_SCHEMA):
        return False
    return True


def _configure_context(connection_or_url, *, is_offline: bool) -> None:
    options = {
        "target_metadata": load_target_metadata(),
        "version_table_schema": APP_SCHEMA,
        "include_schemas": True,
        "include_object": include_object,
        "compare_type": True,
        "compare_server_default": True,
    }
    if is_offline:
        context.configure(url=connection_or_url, literal_binds=True, **options)
    else:
        context.configure(connection=connection_or_url, **options)


def run_migrations_offline() -> None:
    _configure_context(get_migration_url(), is_offline=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_migration_url(), poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            _configure_context(connection, is_offline=False)
            # El bloqueo va dentro de begin_transaction: si se ejecuta antes, SQLAlchemy abre
            # una transacción implícita que Alembic no confirma y las migraciones se revierten.
            with context.begin_transaction():
                _acquire_migration_lock(connection)
                context.run_migrations()
    finally:
        engine.dispose()


def _acquire_migration_lock(connection: Connection) -> None:
    """Impide migraciones concurrentes: el bloqueo de sesión se libera al cerrar la conexión."""
    acquired = connection.execute(
        text("SELECT pg_try_advisory_lock(hashtext(:key))"), {"key": MIGRATION_LOCK_KEY}
    ).scalar()
    if not acquired:
        raise RuntimeError("Otra migración de EventPass está en curso; abortando")


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
