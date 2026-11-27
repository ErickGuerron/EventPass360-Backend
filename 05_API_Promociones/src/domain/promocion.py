"""Reglas puras de promociones por cantidad total: tramos, redondeo y rangos sin solape.

Sin Flask ni SQL. Los importes se calculan con Decimal (RN-05).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from eventpass_common.errors import BadRequestError, ConflictError

ESTADO_ACTIVO = "ACTIVO"
ESTADO_INACTIVO = "INACTIVO"
ESTADOS_VALIDOS = frozenset({ESTADO_ACTIVO, ESTADO_INACTIVO})
PORCENTAJE_MINIMO = Decimal("0")
PORCENTAJE_MAXIMO = Decimal("100")
_CENTESIMA = Decimal("0.01")
_SIN_LIMITE = 2_147_483_647  # Máximo de int4: cota superior equivalente a "sin límite" en la BD.


class RangoSolapadoError(ConflictError):
    """Un rango activo se solapa con otro rango activo (RN-08, CP-17)."""

    default_message = "El rango de cantidades se solapa con una promoción activa"


@dataclass(frozen=True, slots=True)
class Promocion:
    """Tramo de descuento. ``cantidad_max`` nulo significa sin límite superior."""

    id: int | None
    cantidad_min: int
    cantidad_max: int | None
    porcentaje: Decimal
    estado: str

    @property
    def esta_activa(self) -> bool:
        return self.estado == ESTADO_ACTIVO

    def solapa_con(self, otra: Promocion) -> bool:
        return self.cantidad_min <= _maximo_efectivo(
            otra
        ) and otra.cantidad_min <= _maximo_efectivo(self)

    def contiene(self, cantidad: int) -> bool:
        return self.cantidad_min <= cantidad <= _maximo_efectivo(self)


@dataclass(frozen=True, slots=True)
class Descuento:
    porcentaje: Decimal
    promocion_id: int | None


def validar_porcentaje(porcentaje: Decimal) -> None:
    if not porcentaje.is_finite() or not PORCENTAJE_MINIMO <= porcentaje <= PORCENTAJE_MAXIMO:
        raise BadRequestError("porcentaje debe estar entre 0 y 100")


def validar_rango(cantidad_min: int, cantidad_max: int | None, porcentaje: Decimal) -> None:
    """Aplica RN-08: mínimo >= 1, máximo nulo o >= mínimo, porcentaje entre 0 y 100."""
    if cantidad_min < 1:
        raise BadRequestError("cantidad_min debe ser mayor o igual a 1")
    if cantidad_max is not None and cantidad_max < cantidad_min:
        raise BadRequestError("cantidad_max debe ser nulo o mayor o igual a cantidad_min")
    validar_porcentaje(porcentaje)


def validar_promocion_para_guardar(candidata: Promocion, existentes: Iterable[Promocion]) -> None:
    """Reglas previas a persistir: rango válido y sin solape con otra promoción activa."""
    validar_rango(candidata.cantidad_min, candidata.cantidad_max, candidata.porcentaje)
    if buscar_solape(candidata, existentes) is not None:
        raise RangoSolapadoError()


def buscar_solape(candidata: Promocion, existentes: Iterable[Promocion]) -> Promocion | None:
    """Devuelve la primera promoción activa distinta de la candidata que comparte un valor."""
    if not candidata.esta_activa:
        return None
    for existente in existentes:
        if not existente.esta_activa or existente.id == candidata.id:
            continue
        if candidata.solapa_con(existente):
            return existente
    return None


def resolver_descuento(cantidad_total: int, promociones: Iterable[Promocion]) -> Descuento:
    """Descuento por cantidad total del carrito (RN-01). Sin tramo aplicable: cero (RN-14)."""
    aplicable = _promocion_mas_especifica(cantidad_total, promociones)
    if aplicable is None:
        return Descuento(porcentaje=Decimal("0"), promocion_id=None)
    return Descuento(porcentaje=aplicable.porcentaje, promocion_id=aplicable.id)


def formatear_porcentaje(porcentaje: Decimal) -> str:
    """Representación decimal con dos cifras y redondeo ROUND_HALF_UP (RN-05)."""
    return str(porcentaje.quantize(_CENTESIMA, rounding=ROUND_HALF_UP))


def _promocion_mas_especifica(
    cantidad_total: int, promociones: Iterable[Promocion]
) -> Promocion | None:
    candidatas = [p for p in promociones if p.esta_activa and p.contiene(cantidad_total)]
    if not candidatas:
        return None
    return max(candidatas, key=lambda promocion: promocion.cantidad_min)


def _maximo_efectivo(promocion: Promocion) -> int:
    return promocion.cantidad_max if promocion.cantidad_max is not None else _SIN_LIMITE
