"""Caso de uso de login: un único rechazo genérico para credenciales o usuario inactivo."""

from __future__ import annotations

from eventpass_common.errors import UnauthorizedError

from src.features.login.schema import LoginCommand
from src.ports import STATUS_ACTIVE, IssuedToken, PasswordHasher, TokenIssuer, UserRepository

INVALID_CREDENTIALS_MESSAGE = "Credenciales inválidas"


class LoginHandler:
    def __init__(
        self,
        repository: UserRepository,
        hasher: PasswordHasher,
        issuer: TokenIssuer,
    ) -> None:
        self._repository = repository
        self._hasher = hasher
        self._issuer = issuer

    def execute(self, command: LoginCommand) -> IssuedToken:
        credentials = self._repository.find_credentials_by_email(command.correo)
        if credentials is None:
            self._hasher.verify_against_dummy(command.password)
            raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)

        password_ok = self._hasher.verify(credentials.password_hash, command.password)
        if not password_ok or credentials.estado != STATUS_ACTIVE:
            raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)

        return self._issuer.issue(user_id=credentials.user_id, role=credentials.rol_nombre)
