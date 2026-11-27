"""Contratos del servicio Usuarios: puertos que los casos de uso necesitan y sus resultados."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

ROLE_CLIENT = "CLIENTE"
STATUS_ACTIVE = "ACTIVO"


class EmailAlreadyRegisteredError(Exception):
    """El correo ya pertenece a otro usuario (restricción única de la base de datos)."""


@dataclass(frozen=True, slots=True)
class StoredCredentials:
    """Datos necesarios para autenticar a un usuario; nunca se exponen en respuestas."""

    user_id: int
    password_hash: str
    estado: str
    rol_nombre: str


@dataclass(frozen=True, slots=True)
class CustomerProfile:
    """Datos de contacto que Facturación necesita; no incluye credenciales."""

    user_id: int
    nombre: str
    correo: str


@dataclass(frozen=True, slots=True)
class IssuedToken:
    access_token: str
    expires_in: int


class UserRepository(Protocol):
    def find_role_id(self, nombre: str) -> int | None: ...

    def insert_user(self, *, nombre: str, correo: str, password_hash: str, rol_id: int) -> int:
        """Inserta un usuario ACTIVO. Lanza EmailAlreadyRegisteredError si el correo existe."""

    def find_credentials_by_email(self, correo: str) -> StoredCredentials | None: ...

    def find_customer(self, user_id: int) -> CustomerProfile | None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...

    def verify_against_dummy(self, password: str) -> None:
        """Gasta el mismo costo de verificación cuando el usuario no existe."""


class TokenIssuer(Protocol):
    def issue(self, *, user_id: int, role: str) -> IssuedToken: ...
