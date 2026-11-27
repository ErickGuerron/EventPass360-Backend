"""Caso de uso: crear promoción con rango válido y sin solape activo (RN-08, CP-17)."""

from __future__ import annotations

from typing import Any

from src.domain.promocion import Promocion, validar_promocion_para_guardar
from src.domain.promocion_repositorio import PromocionesRepositorio


def crear_promocion(repositorio: PromocionesRepositorio, campos: dict[str, Any]) -> Promocion:
    candidata = Promocion(id=None, **campos)
    validar_promocion_para_guardar(candidata, repositorio.listar_activas())
    return repositorio.insertar(candidata)
