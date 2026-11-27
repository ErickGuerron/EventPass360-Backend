"""Concurrencia de registro contra PostgreSQL real.

Varios hilos registran el MISMO correo a la vez: exactamente uno debe obtener 201 y el resto 409
(UNIQUE de usuarios.correo). No debe quedar más de una fila para ese correo.
"""

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eventpass_common.config import load_service_settings
from sqlalchemy import create_engine, text
from src.bootstrap import create_app
from src.infrastructure.security.token_issuer import Es256TokenIssuer

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
HILOS = 8

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="TEST_DATABASE_URL no configurada: no hay PostgreSQL de pruebas disponible",
    ),
]


@pytest.fixture
def app_con_pool():
    key = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    settings = load_service_settings(
        "usuarios",
        5001,
        env={"DATABASE_URL": TEST_DATABASE_URL, "DATABASE_POOL_SIZE": str(HILOS + 2)},
    )
    issuer = Es256TokenIssuer(key, issuer="eventpass360-usuarios", audience="eventpass360-api")
    return create_app(settings, token_issuer=issuer)


def test_mismo_correo_en_paralelo_solo_registra_uno(app_con_pool):
    correo = f"concurrente-{uuid.uuid4().hex[:12]}@example.com"
    barrera = threading.Barrier(HILOS)

    def registrar(_):
        cliente = app_con_pool.test_client()
        barrera.wait(timeout=10)
        return cliente.post(
            "/api/registro",
            json={"nombre": "Concurrente", "correo": correo, "password": "ClaveSegura123"},
        ).status_code

    with ThreadPoolExecutor(max_workers=HILOS) as pool:
        codigos = list(pool.map(registrar, range(HILOS)))

    assert codigos.count(201) == 1, codigos
    assert codigos.count(409) == HILOS - 1, codigos
    engine = create_engine(TEST_DATABASE_URL, pool_size=2, max_overflow=0)
    try:
        with engine.connect() as connection:
            filas = connection.execute(
                text("SELECT count(*) FROM eventpass.usuarios WHERE correo = :c"), {"c": correo}
            ).scalar_one()
    finally:
        engine.dispose()
    assert filas == 1
