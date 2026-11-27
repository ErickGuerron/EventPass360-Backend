"""Arranque de producción: sin clave o configuración JWT válida el proceso no arranca."""

import pytest
from eventpass_common.config import ConfigurationError
from src.bootstrap import create_production_app

BASE_ENV = {
    "JWT_ISSUER": "eventpass360-usuarios",
    "JWT_AUDIENCE": "eventpass360-api",
}


def test_production_app_refuses_to_start_without_private_key():
    with pytest.raises(ConfigurationError, match="JWT_PRIVATE_KEY"):
        create_production_app(env=BASE_ENV)


def test_production_app_requires_issuer_and_audience(ec_private_pem):
    env = {"JWT_PRIVATE_KEY": ec_private_pem.replace("\n", "\\n")}

    with pytest.raises(ConfigurationError, match="JWT_ISSUER"):
        create_production_app(env=env)


def test_production_app_starts_with_valid_configuration(ec_private_pem):
    env = {**BASE_ENV, "JWT_PRIVATE_KEY": ec_private_pem.replace("\n", "\\n")}

    app = create_production_app(env=env)

    assert app.test_client().get("/health/live").status_code == 200
