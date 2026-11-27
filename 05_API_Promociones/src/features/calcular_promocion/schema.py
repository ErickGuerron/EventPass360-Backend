"""DTO de cálculo interno: cantidad_total entera y positiva (RN-01). Cualquier otra forma es 400."""

from __future__ import annotations

from typing import Any

from eventpass_common.errors import BadRequestError

_CAMPOS_PERMITIDOS = frozenset({"cantidad_total"})


def parse_cantidad_total(body: Any) -> int:
    if not isinstance(body, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    if set(body) - _CAMPOS_PERMITIDOS:
        raise BadRequestError("El cuerpo contiene campos no admitidos")
    cantidad = body.get("cantidad_total")
    if isinstance(cantidad, bool) or not isinstance(cantidad, int):
        raise BadRequestError("cantidad_total debe ser un entero")
    if cantidad < 1:
        raise BadRequestError("cantidad_total debe ser mayor o igual a 1")
    return cantidad
