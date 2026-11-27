import pytest
from eventpass_common.config import ConfigurationError, load_service_settings


def test_defaults_are_loopback_and_fail_closed_on_database():
    settings = load_service_settings("compras", 5000, env={})

    assert settings.host == "127.0.0.1"
    assert settings.port == 5000
    assert settings.database_url is None
    assert settings.log_level == "INFO"


def test_service_specific_port_overrides_default():
    settings = load_service_settings("compras", 5000, env={"COMPRAS_PORT": "5100"})

    assert settings.port == 5100


def test_clave_publica_en_una_linea_se_restaura_con_saltos_reales():
    pem_en_linea = "-----BEGIN PUBLIC KEY-----\\nABC123\\n-----END PUBLIC KEY-----"

    settings = load_service_settings("compras", 5000, env={"JWT_PUBLIC_KEY": pem_en_linea})

    assert settings.jwt_public_key == (
        "-----BEGIN PUBLIC KEY-----\nABC123\n-----END PUBLIC KEY-----"
    )


def test_clave_publica_ausente_es_none():
    settings = load_service_settings("compras", 5000, env={})

    assert settings.jwt_public_key is None


@pytest.mark.parametrize(
    "env",
    [
        {"COMPRAS_PORT": "abc"},
        {"COMPRAS_PORT": "70000"},
        {"LOG_LEVEL": "TRACE"},
        {"DATABASE_URL": "postgresql://sin-driver@host/db"},
        {"DATABASE_POOL_SIZE": "50"},
    ],
)
def test_invalid_configuration_fails_fast(env):
    with pytest.raises(ConfigurationError):
        load_service_settings("compras", 5000, env=env)
