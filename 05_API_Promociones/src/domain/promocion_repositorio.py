"""Puerto de persistencia de promociones: el dominio depende solo de esta forma."""

from __future__ import annotations

from typing import Protocol

from eventpass_common.pagination import Page, PageRequest

from src.domain.promocion import Promocion


class PromocionesRepositorio(Protocol):
    def listar(self, pagina: PageRequest) -> Page[Promocion]: ...

    def obtener(self, promocion_id: int) -> Promocion | None: ...

    def listar_activas(self) -> list[Promocion]: ...

    def insertar(self, promocion: Promocion) -> Promocion: ...

    def actualizar(self, promocion: Promocion) -> Promocion | None: ...
