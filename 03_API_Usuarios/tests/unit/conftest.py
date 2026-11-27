"""Fixtures de pruebas unitarias: claves EC de prueba, repositorio en memoria y cliente HTTP."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eventpass_common.config import load_service_settings
from src.bootstrap import create_app
from src.infrastructure.security.token_issuer import Es256TokenIssuer
from src.ports import CustomerProfile, EmailAlreadyRegisteredError, StoredCredentials

ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"


@pytest.fixture(scope="session")
def ec_private_pem() -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


@pytest.fixture(scope="session")
def ec_public_pem(ec_private_pem: str) -> str:
    key = serialization.load_pem_private_key(ec_private_pem.encode(), password=None)
    return (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )


@dataclass
class _FakeUser:
    user_id: int
    correo: str
    password_hash: str
    estado: str
    rol_nombre: str
    nombre: str = ""


class FakeUserRepository:
    """Repositorio en memoria que cumple el contrato UserRepository."""

    def __init__(self, roles: dict[str, int] | None = None) -> None:
        self.roles = {"CLIENTE": 1} if roles is None else dict(roles)
        self.users: list[_FakeUser] = []

    def find_role_id(self, nombre: str) -> int | None:
        return self.roles.get(nombre)

    def insert_user(self, *, nombre: str, correo: str, password_hash: str, rol_id: int) -> int:
        if any(user.correo == correo for user in self.users):
            raise EmailAlreadyRegisteredError(correo)
        rol_nombre = next(name for name, value in self.roles.items() if value == rol_id)
        user_id = len(self.users) + 1
        self.users.append(_FakeUser(user_id, correo, password_hash, "ACTIVO", rol_nombre, nombre))
        return user_id

    def find_credentials_by_email(self, correo: str) -> StoredCredentials | None:
        for user in self.users:
            if user.correo == correo:
                return StoredCredentials(
                    user_id=user.user_id,
                    password_hash=user.password_hash,
                    estado=user.estado,
                    rol_nombre=user.rol_nombre,
                )
        return None

    def find_customer(self, user_id: int) -> CustomerProfile | None:
        for user in self.users:
            if user.user_id == user_id:
                return CustomerProfile(user_id=user.user_id, nombre=user.nombre, correo=user.correo)
        return None

    def set_estado(self, correo: str, estado: str) -> None:
        for user in self.users:
            if user.correo == correo:
                user.estado = estado


@pytest.fixture
def fake_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def token_issuer(ec_private_pem: str) -> Es256TokenIssuer:
    return Es256TokenIssuer(ec_private_pem, issuer=ISSUER, audience=AUDIENCE)


@pytest.fixture
def api_client(fake_repository: FakeUserRepository, token_issuer: Es256TokenIssuer):
    settings = load_service_settings("usuarios", 5001, env={})
    app = create_app(settings, user_repository=fake_repository, token_issuer=token_issuer)
    return app.test_client()


@pytest.fixture
def roles_without_client(token_issuer: Es256TokenIssuer, fake_repository: FakeUserRepository):
    """Cliente HTTP cuyo repositorio no tiene el rol CLIENTE sembrado."""
    fake_repository.roles = {}
    settings = load_service_settings("usuarios", 5001, env={})
    app = create_app(settings, user_repository=fake_repository, token_issuer=token_issuer)
    return app.test_client()
