"""Caso de uso: consultar promociones (listado paginado y detalle)."""

from __future__ import annotations

from eventpass_common.errors import NotFoundError
from eventpass_common.pagination import Page, PageRequest
from src.domain.promocion import Promocion
from src.domain.promocion_repositorio import PromocionesRepositorio


def listar_promociones(repositorio: PromocionesRepositorio, pagina: PageRequest) -> Page[Promocion]:
    return repositorio.listar(pagina)


def obtener_promocion(repositorio: PromocionesRepositorio, promocion_id: int) -> Promocion:
    promocion = repositorio.obtener(promocion_id)
    if promocion is None:
        raise NotFoundError("Promoción inexistente")
    return promocion
