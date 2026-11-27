"""Caso de uso de registro público: siempre crea un usuario con rol CLIENTE."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from eventpass_common.errors import ConflictError, DependencyUnavailableError

from src.features.registro.schema import RegisterCommand
from src.ports import (
    ROLE_CLIENT,
    EmailAlreadyRegisteredError,
    PasswordHasher,
    UserRepository,
)

logger = logging.getLogger("eventpass.usuarios.registro")


@dataclass(frozen=True, slots=True)
class RegisteredClient:
    id: int
    nombre: str
    correo: str


class RegisterClientHandler:
    def __init__(self, repository: UserRepository, hasher: PasswordHasher) -> None:
        self._repository = repository
        self._hasher = hasher

    def execute(self, command: RegisterCommand) -> RegisteredClient:
        role_id = self._repository.find_role_id(ROLE_CLIENT)
        if role_id is None:
            logger.error("Rol CLIENTE no disponible para el registro", extra={"role": ROLE_CLIENT})
            raise DependencyUnavailableError("Registro no disponible temporalmente")

        try:
            user_id = self._repository.insert_user(
                nombre=command.nombre,
                correo=command.correo,
                password_hash=self._hasher.hash(command.password),
                rol_id=role_id,
            )
        except EmailAlreadyRegisteredError as exc:
            raise ConflictError("Ya existe una cuenta con ese correo") from exc

        return RegisteredClient(id=user_id, nombre=command.nombre, correo=command.correo)
