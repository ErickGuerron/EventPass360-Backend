"""Lectura del .env raíz y reparto de variables por servicio (CP-21, RNF de secretos)."""

from __future__ import annotations

from pathlib import Path

import pytest

from orchestrator.config import (
    ConfigError,
    build_child_env,
    load_root_env,
    minimal_system_env,
    parse_env_file,
)
from orchestrator.services import default_services, services_by_name

ROOT_ENV = {
    "LOG_LEVEL": "INFO",
    "COMPRAS_HOST": "127.0.0.1",
    "COMPRAS_PORT": "5000",
    "USUARIOS_HOST": "127.0.0.1",
    "USUARIOS_PORT": "5001",
    "USUARIOS_DATABASE_URL": "postgresql+psycopg://usuarios-rol",
    "EVENTOS_HOST": "127.0.0.1",
    "EVENTOS_PORT": "5002",
    "EVENTOS_DATABASE_URL": "postgresql+psycopg://eventos-rol",
    "PROMOCIONES_HOST": "127.0.0.1",
    "PROMOCIONES_PORT": "5003",
    "PROMOCIONES_DATABASE_URL": "postgresql+psycopg://promociones-rol",
    "FACTURACION_HOST": "127.0.0.1",
    "FACTURACION_PORT": "5004",
    "FACTURACION_DATABASE_URL": "postgresql+psycopg://facturacion-rol",
    "GATEWAY_HOST": "127.0.0.1",
    "GATEWAY_PORT": "3000",
    "DATABASE_URL": "postgresql+psycopg://sin-prefijo",
    "JWT_PUBLIC_KEY": "clave-publica-de-prueba",
    "JWT_PRIVATE_KEY": "PRIVATE-KEY-SENTINEL",
    "JWT_ISSUER": "emisor-prueba",
    "JWT_AUDIENCE": "audiencia-prueba",
    "INTERNAL_SERVICE_TOKEN": "token-interno-sentinel-0123456789",
    "COMPRAS_BASE_URL": "http://127.0.0.1:5000",
    "USUARIOS_BASE_URL": "http://127.0.0.1:5001",
    "EVENTOS_BASE_URL": "http://127.0.0.1:5002",
    "PROMOCIONES_BASE_URL": "http://127.0.0.1:5003",
    "FACTURACION_BASE_URL": "http://127.0.0.1:5004",
}

SYSTEM_ENV = {
    "PATH": "C:\\bin",
    "SYSTEMROOT": "C:\\Windows",
    "TEMP": "C:\\Temp",
    "TMP": "C:\\Temp",
    "HOME": "/home/operador",
    "AWS_SECRET_ACCESS_KEY": "no-debe-llegar",
    "PYTHONPATH": "ruta-ajena",
}


def _child(name: str, root_env: dict[str, str] = ROOT_ENV) -> dict[str, str]:
    return build_child_env(services_by_name(default_services())[name], root_env, SYSTEM_ENV)


def test_parse_env_file_accepts_comments_quotes_and_equals_in_value() -> None:
    text = "# comentario\n\nA=1\nB = \"dos\"\nC='tres'\nJWT_PUBLIC_KEY=abc==\n"

    assert parse_env_file(text) == {
        "A": "1",
        "B": "dos",
        "C": "tres",
        "JWT_PUBLIC_KEY": "abc==",
    }


def test_parse_env_file_rejects_duplicate_keys() -> None:
    with pytest.raises(ConfigError, match="EVENTOS_PORT"):
        parse_env_file("EVENTOS_PORT=5002\nEVENTOS_PORT=5099\n")


def test_parse_env_file_error_never_reveals_the_value() -> None:
    with pytest.raises(ConfigError) as excinfo:
        parse_env_file("linea sin igual SECRETO-VISIBLE\n")

    assert "SECRETO-VISIBLE" not in str(excinfo.value)
    assert "1" in str(excinfo.value)


def test_missing_env_file_is_an_empty_configuration(root: Path) -> None:
    assert load_root_env(root / ".env") == {}


def test_load_root_env_reads_the_file(root: Path) -> None:
    (root / ".env").write_text("EVENTOS_PORT=5002\n", encoding="utf-8")

    assert load_root_env(root / ".env") == {"EVENTOS_PORT": "5002"}


def test_each_service_receives_its_own_port_and_host() -> None:
    assert _child("eventos")["EVENTOS_PORT"] == "5002"
    assert _child("eventos")["EVENTOS_HOST"] == "127.0.0.1"
    assert "PROMOCIONES_PORT" not in _child("eventos")


def test_database_url_comes_only_from_the_service_prefixed_variable() -> None:
    assert _child("eventos")["DATABASE_URL"] == "postgresql+psycopg://eventos-rol"
    assert _child("usuarios")["DATABASE_URL"] == "postgresql+psycopg://usuarios-rol"
    for name in ("compras", "gateway"):
        assert "DATABASE_URL" not in _child(name)
    for name in ("eventos", "usuarios", "promociones", "facturacion", "compras", "gateway"):
        assert "sin-prefijo" not in _child(name).values()


def test_private_key_is_delivered_only_to_usuarios() -> None:
    for name in ("eventos", "promociones", "facturacion", "compras", "gateway"):
        assert "JWT_PRIVATE_KEY" not in _child(name)
        assert "PRIVATE-KEY-SENTINEL" not in _child(name).values()
    assert _child("usuarios")["JWT_PRIVATE_KEY"] == "PRIVATE-KEY-SENTINEL"


def test_internal_token_goes_only_to_services_that_check_or_send_it() -> None:
    for name in ("compras", "eventos", "promociones", "facturacion"):
        assert _child(name)["INTERNAL_SERVICE_TOKEN"] == ROOT_ENV["INTERNAL_SERVICE_TOKEN"]
    for name in ("usuarios", "gateway"):
        assert "INTERNAL_SERVICE_TOKEN" not in _child(name)


def test_compras_receives_upstream_urls_and_gateway_receives_base_urls() -> None:
    compras = _child("compras")
    assert compras["EVENTOS_BASE_URL"] == "http://127.0.0.1:5002"
    assert compras["PROMOCIONES_BASE_URL"] == "http://127.0.0.1:5003"
    assert "USUARIOS_BASE_URL" not in compras
    assert "FACTURACION_BASE_URL" not in compras
    assert "COMPRAS_BASE_URL" not in compras

    gateway = _child("gateway")
    for key in (
        "COMPRAS_BASE_URL",
        "USUARIOS_BASE_URL",
        "EVENTOS_BASE_URL",
        "PROMOCIONES_BASE_URL",
        "FACTURACION_BASE_URL",
    ):
        assert gateway[key] == ROOT_ENV[key]
    assert "JWT_PUBLIC_KEY" not in gateway


def test_child_env_has_only_mapped_keys_and_minimal_system_keys() -> None:
    env = _child("eventos")

    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert "PYTHONPATH" not in env
    assert env["PYTHONUNBUFFERED"] == "1"
    assert env["PATH"] == "C:\\bin"


def test_missing_required_variable_names_the_key_without_values() -> None:
    incomplete = {key: value for key, value in ROOT_ENV.items() if key != "JWT_PRIVATE_KEY"}

    with pytest.raises(ConfigError) as excinfo:
        _child("usuarios", incomplete)

    assert "JWT_PRIVATE_KEY" in str(excinfo.value)
    assert "clave-publica-de-prueba" not in str(excinfo.value)


def test_minimal_system_env_by_platform() -> None:
    windows = minimal_system_env(SYSTEM_ENV, platform="win32")
    posix = minimal_system_env(SYSTEM_ENV, platform="linux")

    assert set(windows) == {"PATH", "SYSTEMROOT", "TEMP", "TMP"}
    assert set(posix) == {"PATH", "HOME"}


def test_documented_env_template_declares_only_keys_the_orchestrator_knows() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    block = readme.split("```dotenv\n", 1)[1].split("```", 1)[0]
    keys = set(parse_env_file(block))
    known = {"LOG_LEVEL"}
    for service in default_services():
        known.update(service.forward)
        known.update(root for _child_key, root in service.aliases)
        known.update(service.required)

    assert keys
    assert keys <= known
