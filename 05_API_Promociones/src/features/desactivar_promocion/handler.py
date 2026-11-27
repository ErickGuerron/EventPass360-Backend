"""Caso de uso: baja lógica de una promoción (estado INACTIVO). El registro se conserva (RN-09)."""

from __future__ import annotations

from dataclasses import replace

from eventpass_common.errors import NotFoundError
from src.domain.promocion import ESTADO_INACTIVO
from src.domain.promocion_repositorio import PromocionesRepositorio


def desactivar_promocion(repositorio: PromocionesRepositorio, promocion_id: int) -> None:
    actual = repositorio.obtener(promocion_id)
    if actual is None:
        raise NotFoundError("Promoción inexistente")
    if actual.estado != ESTADO_INACTIVO:
        repositorio.actualizar(replace(actual, estado=ESTADO_INACTIVO))
