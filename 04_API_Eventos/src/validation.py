"""Validación de entrada compartida por las features de Eventos.

Convierte valores JSON o de query string en tipos del dominio. Todo valor fuera de contrato
es 400 BAD_REQUEST antes de tocar la base de datos. Dinero como Decimal; nunca floats.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable, Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from eventpass_common.errors import BadRequestError

MONEY_PATTERN = re.compile(r"^-?\d{1,10}(\.\d{1,2})?$")
CENTS = Decimal("0.01")


def require_object(body: object) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    return body


def reject_unknown_fields(body: Mapping[str, Any], allowed: Iterable[str]) -> None:
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        raise BadRequestError(f"Campos no permitidos: {', '.join(unknown)}")


def require_changes(changes: Mapping[str, Any]) -> None:
    if not changes:
        raise BadRequestError("No hay campos para actualizar")


def as_text(value: object, name: str, *, max_length: int) -> str:
    if not isinstance(value, str):
        raise BadRequestError(f"{name} debe ser texto")
    text = value.strip()
    if not text:
        raise BadRequestError(f"{name} es obligatorio")
    if len(text) > max_length:
        raise BadRequestError(f"{name} no puede superar {max_length} caracteres")
    return text


def as_optional_text(value: object, name: str, *, max_length: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise BadRequestError(f"{name} debe ser texto o nulo")
    text = value.strip()
    if not text:
        return None
    if len(text) > max_length:
        raise BadRequestError(f"{name} no puede superar {max_length} caracteres")
    return text


def as_integer(value: object, name: str, *, minimum: int) -> int:
    """Acepta solo enteros JSON: rechaza booleanos, cadenas, floats y nulos."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadRequestError(f"{name} debe ser un entero")
    if value < minimum:
        raise BadRequestError(f"{name} debe ser mayor o igual a {minimum}")
    return value


def as_money(value: object, name: str) -> Decimal:
    """Dinero como cadena decimal (o entero) con hasta dos decimales, no negativo."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise BadRequestError(f'{name} debe ser una cadena decimal, por ejemplo "25.00"')
    raw = str(value).strip()
    if not MONEY_PATTERN.match(raw):
        raise BadRequestError(f"{name} debe tener como máximo 2 decimales y 10 enteros")
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise BadRequestError(f"{name} no es un importe válido") from exc
    if amount < 0:
        raise BadRequestError(f"{name} no puede ser negativo")
    return amount.quantize(CENTS, rounding=ROUND_HALF_UP)


def as_datetime(value: object, name: str) -> dt.datetime:
    """Fecha ISO 8601 con desplazamiento obligatorio; la sufijo Z se acepta."""
    if not isinstance(value, str):
        raise BadRequestError(f"{name} debe ser una fecha ISO 8601 con zona horaria")
    normalized = value.strip()
    if normalized.endswith(("Z", "z")):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise BadRequestError(f"{name} debe ser una fecha ISO 8601 válida") from exc
    if parsed.tzinfo is None:
        raise BadRequestError(f"{name} debe incluir zona horaria")
    return parsed


def as_enum(value: object, name: str, allowed: frozenset[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        options = ", ".join(sorted(allowed))
        raise BadRequestError(f"{name} debe ser uno de: {options}")
    return value


def parse_optional_int_arg(raw: str | None, name: str) -> int | None:
    """Parámetro de consulta opcional de tipo entero positivo."""
    if raw is None or raw == "":
        return None
    if not re.fullmatch(r"\d+", raw):
        raise BadRequestError(f"{name} debe ser un entero positivo")
    value = int(raw)
    if value < 1:
        raise BadRequestError(f"{name} debe ser un entero positivo")
    return value


def parse_optional_text_arg(raw: str | None, name: str, *, max_length: int) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    if len(text) > max_length:
        raise BadRequestError(f"{name} no puede superar {max_length} caracteres")
    return text
