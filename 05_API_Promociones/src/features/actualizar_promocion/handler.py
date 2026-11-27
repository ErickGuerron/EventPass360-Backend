"""Caso de uso: actualizar promoción (PATCH/PUT). Un campo omitido conserva su valor almacenado."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from eventpass_common.errors import NotFoundError
from src.domain.promocion import Promocion, validar_promocion_para_guardar
from src.domain.promocion_repositorio import PromocionesRepositorio


def actualizar_promocion(
    repositorio: PromocionesRepositorio, promocion_id: int, cambios: dict[str, Any]
) -> Promocion:
    actual = repositorio.obtener(promocion_id)
    if actual is None:
        raise NotFoundError("Promoción inexistente")
    fusionada = replace(actual, **cambios)
    validar_promocion_para_guardar(fusionada, repositorio.listar_activas())
    guardada = repositorio.actualizar(fusionada)
    if guardada is None:
        raise NotFoundError("Promoción inexistente")
    return guardada
