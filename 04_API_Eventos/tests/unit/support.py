"""Ayudas de prueba: cliente Flask con repositorios falsos y cabeceras de autorización."""

from __future__ import annotations

from eventpass_common.config import load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app

from tests.unit.fakes import FakeWorld


def build_client(env: dict[str, str], world: FakeWorld | None = None):
    """Aplicación real con puertos falsos: sin PostgreSQL ni red."""
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=env)
    resolved_world = world or FakeWorld()
    app = create_app(settings, env=env, repositories=resolved_world.repositories())
    return app.test_client()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
