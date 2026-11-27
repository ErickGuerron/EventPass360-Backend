"""Contrato de entrada de POST /api/registro: campos permitidos y validación de formato."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from eventpass_common.errors import BadRequestError

NAME_MAX_LENGTH = 120
EMAIL_MAX_LENGTH = 254
PASSWORD_MIN_LENGTH = 8
_ALLOWED_FIELDS = frozenset({"nombre", "correo", "password"})
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True, slots=True)
class RegisterCommand:
    nombre: str
    correo: str
    password: str


def parse_register_body(payload: object) -> RegisterCommand:
    """Valida el cuerpo. Cualquier campo fuera de nombre/correo/password (p. ej. rol) se rechaza."""
    if not isinstance(payload, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    if not set(payload).issubset(_ALLOWED_FIELDS):
        raise BadRequestError("El registro no admite campos adicionales, como el rol")
    return RegisterCommand(
        nombre=_parse_name(payload.get("nombre")),
        correo=_parse_email(payload.get("correo")),
        password=_parse_password(payload.get("password")),
    )


def _parse_name(value: Any) -> str:
    name = _required_text(value, "nombre")
    if len(name) > NAME_MAX_LENGTH:
        raise BadRequestError(f"nombre no puede superar {NAME_MAX_LENGTH} caracteres")
    return name


def _parse_email(value: Any) -> str:
    email = _required_text(value, "correo").lower()
    if len(email) > EMAIL_MAX_LENGTH or not _EMAIL_PATTERN.match(email):
        raise BadRequestError("correo no tiene un formato válido")
    return email


def _parse_password(value: Any) -> str:
    if not isinstance(value, str):
        raise BadRequestError("password debe ser texto")
    if len(value) < PASSWORD_MIN_LENGTH:
        raise BadRequestError(f"password debe tener al menos {PASSWORD_MIN_LENGTH} caracteres")
    return value


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BadRequestError(f"{field} es obligatorio")
    return value.strip()
