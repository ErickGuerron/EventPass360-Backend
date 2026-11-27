"""Fixtures unitarias: repositorio en memoria con la misma regla de solape que la BD."""

from __future__ import annotations

from dataclasses import replace

import pytest
from eventpass_common.pagination import Page
from src.domain.promocion import ESTADO_ACTIVO, Promocion, RangoSolapadoError, buscar_solape
from tests.fabricas import construir_app


class RepositorioEnMemoria:
    """Doble del repositorio. Replica EXCLUDE: un solape activo lanza RangoSolapadoError."""

    def __init__(self) -> None:
        self.filas: dict[int, Promocion] = {}
        self._siguiente_id = 1
        self.escrituras = 0

    def listar(self, pagina) -> Page[Promocion]:
        ordenadas = sorted(self.filas.values(), key=lambda p: p.id)
        items = ordenadas[pagina.offset : pagina.offset + pagina.page_size]
        return Page(items=items, total=len(ordenadas), page=pagina.page, page_size=pagina.page_size)

    def obtener(self, promocion_id: int) -> Promocion | None:
        return self.filas.get(promocion_id)

    def listar_activas(self) -> list[Promocion]:
        return [p for p in self.filas.values() if p.estado == ESTADO_ACTIVO]

    def insertar(self, promocion: Promocion) -> Promocion:
        self._exigir_sin_solape(promocion)
        guardada = replace(promocion, id=self._siguiente_id)
        self._siguiente_id += 1
        self.filas[guardada.id] = guardada
        self.escrituras += 1
        return guardada

    def actualizar(self, promocion: Promocion) -> Promocion | None:
        if promocion.id not in self.filas:
            return None
        self._exigir_sin_solape(promocion)
        self.filas[promocion.id] = promocion
        self.escrituras += 1
        return promocion

    def _exigir_sin_solape(self, promocion: Promocion) -> None:
        if buscar_solape(promocion, list(self.filas.values())) is not None:
            raise RangoSolapadoError()


@pytest.fixture
def repositorio() -> RepositorioEnMemoria:
    return RepositorioEnMemoria()


@pytest.fixture
def cliente(claves_jwt, repositorio):
    return construir_app(claves_jwt, repositorio).test_client()
