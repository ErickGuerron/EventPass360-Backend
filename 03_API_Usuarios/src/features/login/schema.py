"""Contrato de entrada de POST /api/login."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from eventpass_common.errors import BadRequestError

_ALLOWED_FIELDS = frozenset({"correo", "password"})


@dataclass(frozen=True, slots=True)
class LoginCommand:
    correo: str
    password: str


def parse_login_body(payload: object) -> LoginCommand:
    if not isinstance(payload, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    if not set(payload).issubset(_ALLOWED_FIELDS):
        raise BadRequestError("El login solo admite correo y password")
    return LoginCommand(
        correo=_required_text(payload.get("correo"), "correo").lower(),
        password=_required_text(payload.get("password"), "password"),
    )


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BadRequestError(f"{field} es obligatorio")
    return value
