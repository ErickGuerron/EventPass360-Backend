"""Caso de uso interno: descuento para la cantidad total del carrito (RN-01, RN-14).

Lee las promociones activas en cada llamada: un cambio se refleja sin reiniciar (RN-03).
"""

from __future__ import annotations

from src.domain.promocion import Descuento, resolver_descuento
from src.domain.promocion_repositorio import PromocionesRepositorio


def calcular_descuento(repositorio: PromocionesRepositorio, cantidad_total: int) -> Descuento:
    return resolver_descuento(cantidad_total, repositorio.listar_activas())
