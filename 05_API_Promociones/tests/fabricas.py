"""Fábricas de prueba: entorno y aplicación Promociones construidos con configuración explícita."""

from __future__ import annotations

from eventpass_common.config import load_service_settings
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME, create_app
from tests.constantes import AUDIENCE, INTERNAL_TOKEN, ISSUER


def entorno_de_prueba(
    claves_jwt: tuple[str, str],
    *,
    con_token_interno: bool = True,
    database_url: str | None = None,
) -> dict[str, str]:
    _, publica_pem = claves_jwt
    entorno = {"JWT_PUBLIC_KEY": publica_pem, "JWT_ISSUER": ISSUER, "JWT_AUDIENCE": AUDIENCE}
    if con_token_interno:
        entorno["INTERNAL_SERVICE_TOKEN"] = INTERNAL_TOKEN
    if database_url is not None:
        entorno["DATABASE_URL"] = database_url
    return entorno


def construir_app(
    claves_jwt: tuple[str, str],
    repositorio=None,
    *,
    con_token_interno: bool = True,
    database_url: str | None = None,
):
    entorno = entorno_de_prueba(
        claves_jwt, con_token_interno=con_token_interno, database_url=database_url
    )
    settings = load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=entorno)
    return create_app(settings, env=entorno, repository=repositorio)
