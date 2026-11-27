"""Contrato JSON de promociones: entrada validada e importes como cadenas decimales."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from eventpass_common.errors import BadRequestError

from src.domain.promocion import (
    ESTADO_ACTIVO,
    ESTADOS_VALIDOS,
    Promocion,
    formatear_porcentaje,
    validar_porcentaje,
)

_CAMPOS_PERMITIDOS = frozenset({"cantidad_min", "cantidad_max", "porcentaje", "estado"})
_MAXIMO_DECIMALES = 2


def parse_campos_promocion(body: Any, *, parcial: bool) -> dict[str, Any]:
    """Valida el cuerpo de creación (``parcial=False``) o de actualización (``parcial=True``).

    En creación devuelve todos los campos con sus valores por defecto. En actualización
    devuelve solo los campos presentes, de modo que un campo omitido conserva su valor.
    """
    if not isinstance(body, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    desconocidos = set(body) - _CAMPOS_PERMITIDOS
    if desconocidos:
        raise BadRequestError("El cuerpo contiene campos no admitidos")

    campos: dict[str, Any] = {}
    if not parcial or "cantidad_min" in body:
        campos["cantidad_min"] = _cantidad_minima(body.get("cantidad_min"))
    if not parcial or "cantidad_max" in body:
        campos["cantidad_max"] = _entero_o_nulo(body.get("cantidad_max"), "cantidad_max")
    if not parcial or "porcentaje" in body:
        campos["porcentaje"] = _porcentaje(body.get("porcentaje"))
    if not parcial or "estado" in body:
        campos["estado"] = _estado(body.get("estado", ESTADO_ACTIVO))
    if not parcial:
        campos.setdefault("cantidad_max", None)
    return campos


def promocion_a_json(promocion: Promocion) -> dict[str, Any]:
    return {
        "id": promocion.id,
        "cantidad_min": promocion.cantidad_min,
        "cantidad_max": promocion.cantidad_max,
        "porcentaje": formatear_porcentaje(promocion.porcentaje),
        "estado": promocion.estado,
    }


def _entero(valor: Any, nombre: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise BadRequestError(f"{nombre} debe ser un entero")
    return valor


def _cantidad_minima(valor: Any) -> int:
    cantidad = _entero(valor, "cantidad_min")
    if cantidad < 1:
        raise BadRequestError("cantidad_min debe ser mayor o igual a 1")
    return cantidad


def _entero_o_nulo(valor: Any, nombre: str) -> int | None:
    if valor is None:
        return None
    return _entero(valor, nombre)


def _porcentaje(valor: Any) -> Decimal:
    """Acepta entero o cadena decimal. Los flotantes se rechazan para no perder precisión."""
    if isinstance(valor, bool) or isinstance(valor, float) or not isinstance(valor, (int, str)):
        raise BadRequestError("porcentaje debe enviarse como cadena decimal o entero")
    try:
        porcentaje = Decimal(str(valor).strip())
    except InvalidOperation as exc:
        raise BadRequestError("porcentaje debe ser un número decimal") from exc
    if not porcentaje.is_finite():
        raise BadRequestError("porcentaje debe ser un número finito")
    if porcentaje.as_tuple().exponent < -_MAXIMO_DECIMALES:
        raise BadRequestError("porcentaje admite como máximo dos decimales")
    validar_porcentaje(porcentaje)
    return porcentaje


def _estado(valor: Any) -> str:
    if not isinstance(valor, str) or valor not in ESTADOS_VALIDOS:
        raise BadRequestError("estado debe ser ACTIVO o INACTIVO")
    return valor
