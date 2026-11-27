"""Base de datos de pruebas de integración en Docker. Nunca apunta a Supabase.

Comandos (ejecutar desde backend/ con un venv que tenga las dependencias de 01_BaseDatos):

    python 01_BaseDatos/scripts/test_db.py up              # crea o arranca el contenedor
    python 01_BaseDatos/scripts/test_db.py prepare         # roles, esquema, migración, grants
    python 01_BaseDatos/scripts/test_db.py env <servicio>  # línea para PowerShell
    python 01_BaseDatos/scripts/test_db.py down            # elimina contenedor y credenciales

Cada paso verifica primero lo que ya existe y solo crea lo que falta. Las credenciales se
generan en cada preparación y se guardan en 01_BaseDatos/.env.test, ignorado por git.
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import psycopg
from psycopg import sql

BASE = Path(__file__).resolve().parents[1]
BACKEND = BASE.parent
CONTAINER = "eventpass-test-pg"
IMAGE = "postgres:16-alpine"
DB_NAME = "eventpass_test"
ADMIN_USER = "postgres"
HOST = "127.0.0.1"
PORT = int(os.environ.get("TEST_DB_PORT", "5433"))
ENV_FILE = BASE / ".env.test"
READY_TIMEOUT_S = 60

SERVICE_ROLES = {
    "migrator": "eventpass_migrator",
    "usuarios": "eventpass_usuarios",
    "eventos": "eventpass_eventos",
    "promociones": "eventpass_promociones",
    "compras": "eventpass_compras",
    "facturacion": "eventpass_facturacion",
}
TABLES = (
    "roles",
    "usuarios",
    "categorias",
    "eventos",
    "tipos_entrada",
    "stock_operaciones",
    "promociones",
    "compras",
    "detalle_compra",
    "facturas",
)
TEST_SEED_ROLES = ("ADMIN", "CLIENTE")


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True)


def _container_exists() -> bool:
    result = subprocess.run(
        ["docker", "inspect", CONTAINER], capture_output=True, text=True, check=False
    )
    return result.returncode == 0


def _read_env() -> dict[str, str]:
    if not ENV_FILE.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in raw and not raw.lstrip().startswith("#"):
            key, _, value = raw.partition("=")
            values[key.strip()] = value.strip()
    return values


def _write_env(values: dict[str, str]) -> None:
    lines = [f"{key}={value}" for key, value in sorted(values.items())]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _admin_dsn(password: str) -> str:
    return f"postgresql://{ADMIN_USER}:{password}@{HOST}:{PORT}/{DB_NAME}"


def _service_url(role: str, password: str) -> str:
    return f"postgresql+psycopg://{role}:{password}@{HOST}:{PORT}/{DB_NAME}"


def _require_admin_password() -> str:
    password = _read_env().get("TEST_ADMIN_PASSWORD")
    if not password:
        raise SystemExit("No hay credenciales locales. Ejecute 'up' primero.")
    return password


def _wait_ready(password: str) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_S
    while True:
        try:
            with psycopg.connect(_admin_dsn(password), connect_timeout=3):
                return
        except psycopg.OperationalError as exc:
            if time.monotonic() > deadline:
                raise SystemExit(f"Postgres no respondió en {READY_TIMEOUT_S}s: {exc}") from exc
            time.sleep(1)


def up() -> None:
    if _container_exists():
        if not ENV_FILE.is_file():
            raise SystemExit(
                "El contenedor existe pero faltan credenciales locales. Ejecute 'down' primero."
            )
        _docker("start", CONTAINER)
        password = _require_admin_password()
        print(f"Contenedor {CONTAINER} reutilizado.")
    else:
        password = secrets.token_urlsafe(24)
        _docker(
            "run",
            "-d",
            "--name",
            CONTAINER,
            "-e",
            f"POSTGRES_PASSWORD={password}",
            "-e",
            f"POSTGRES_DB={DB_NAME}",
            "-p",
            f"{HOST}:{PORT}:5432",
            IMAGE,
        )
        _write_env({"TEST_ADMIN_PASSWORD": password})
        print(f"Contenedor {CONTAINER} creado en {HOST}:{PORT}.")
    _wait_ready(password)
    print("Postgres listo.")


def _run_sql_file(conn: psycopg.Connection, path: Path) -> None:
    conn.execute(path.read_text(encoding="utf-8"))
    print(f"  ejecutado: {path.relative_to(BACKEND)}")


def _report_state(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", (list(SERVICE_ROLES.values()),)
    ).fetchall()
    existing_roles = sorted(row[0] for row in rows)
    schema = conn.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'eventpass'").fetchone()
    tables = _existing_tables(conn)
    print("Estado previo:")
    print(f"  roles existentes: {len(existing_roles)}/{len(SERVICE_ROLES)}")
    print(f"  esquema eventpass: {'sí' if schema else 'no'}")
    print(f"  tablas existentes: {len(tables & set(TABLES))}/{len(TABLES)}")


def _existing_tables(conn: psycopg.Connection) -> set[str]:
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'eventpass'"
    ).fetchall()
    return {row[0] for row in rows}


def _set_role_passwords(conn: psycopg.Connection, passwords: dict[str, str]) -> None:
    for role, password in passwords.items():
        conn.execute(
            sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(password))
        )


def _seed_test_roles(conn: psycopg.Connection) -> None:
    for name in TEST_SEED_ROLES:
        conn.execute(
            "INSERT INTO eventpass.roles (nombre, activo) VALUES (%s, true) "
            "ON CONFLICT (nombre) DO NOTHING",
            (name,),
        )
    print(f"  roles de prueba asegurados: {', '.join(TEST_SEED_ROLES)}")


def _alembic_upgrade(migrator_url: str) -> None:
    environment = {**os.environ, "MIGRATION_DATABASE_URL": migrator_url}
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(BASE / "alembic.ini"), "upgrade", "head"],
        cwd=BASE,
        env=environment,
        check=True,
    )


def _verify(conn: psycopg.Connection) -> None:
    missing = sorted(set(TABLES) - _existing_tables(conn))
    if missing:
        raise SystemExit(f"Faltan tablas tras preparar: {', '.join(missing)}")
    print(f"Verificación: {len(TABLES)} tablas y {len(SERVICE_ROLES)} roles presentes.")


def prepare() -> None:
    env = _read_env()
    admin_password = _require_admin_password()
    role_passwords = {role: secrets.token_urlsafe(24) for role in SERVICE_ROLES.values()}
    with psycopg.connect(_admin_dsn(admin_password), autocommit=True) as conn:
        _report_state(conn)
        print("Aplicando preparación administrativa:")
        _run_sql_file(conn, BASE / "bootstrap.sql")
        _set_role_passwords(conn, role_passwords)
        print("  claves de roles renovadas en el contenedor de prueba")

    for role, password in role_passwords.items():
        env[f"PASSWORD_{role.upper()}"] = password
    _write_env(env | {"TEST_ADMIN_PASSWORD": admin_password})

    print("Migrando con Alembic (upgrade head):")
    _alembic_upgrade(
        _service_url(SERVICE_ROLES["migrator"], role_passwords[SERVICE_ROLES["migrator"]])
    )

    with psycopg.connect(_admin_dsn(admin_password), autocommit=True) as conn:
        _verify(conn)
        print("Aplicando permisos de servicio y semillas de prueba:")
        _run_sql_file(conn, BASE / "grants.sql")
        _seed_test_roles(conn)
        _verify(conn)


def env_line(service: str, output_format: str = "powershell") -> None:
    if service not in SERVICE_ROLES:
        raise SystemExit(f"Servicio desconocido: {service}. Use: {', '.join(SERVICE_ROLES)}")
    env = _read_env()
    password = env.get(f"PASSWORD_{SERVICE_ROLES[service].upper()}")
    if not password:
        raise SystemExit("Sin clave para ese rol. Ejecute 'prepare' primero.")
    url = _service_url(SERVICE_ROLES[service], password)
    admin_password = env[f"PASSWORD_{SERVICE_ROLES['migrator'].upper()}"]
    admin_url = _service_url(SERVICE_ROLES["migrator"], admin_password)
    pairs = (("TEST_DATABASE_URL", url), ("TEST_ADMIN_DATABASE_URL", admin_url))
    for name, value in pairs:
        if output_format == "sh":
            print(f'export {name}="{value}"')
        else:
            print(f'$env:{name} = "{value}"')


def down() -> None:
    if _container_exists():
        _docker("rm", "-f", CONTAINER)
        print(f"Contenedor {CONTAINER} eliminado.")
    else:
        print("No hay contenedor de prueba.")
    if ENV_FILE.is_file():
        ENV_FILE.unlink()
        print("Credenciales locales eliminadas.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Base de datos de pruebas de integración.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("up", help="Crea o arranca el contenedor de pruebas.")
    commands.add_parser("prepare", help="Prepara roles, esquema, migraciones y semillas.")
    env_parser = commands.add_parser("env", help="Imprime TEST_DATABASE_URL para un servicio.")
    env_parser.add_argument("service", choices=list(SERVICE_ROLES))
    env_parser.add_argument(
        "--format", choices=["powershell", "sh"], default="powershell", dest="output_format"
    )
    commands.add_parser("down", help="Elimina el contenedor y las credenciales locales.")
    args = parser.parse_args()

    if args.command == "up":
        up()
    elif args.command == "prepare":
        prepare()
    elif args.command == "env":
        env_line(args.service, args.output_format)
    else:
        down()


if __name__ == "__main__":
    main()
