"""Conceptos de dominio Evento y filtros de búsqueda del catálogo."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Event:
    id: int
    categoria_id: int
    nombre: str
    descripcion: str
    lugar: str
    fecha: dt.datetime
    imagen_url: str | None
    estado: str


@dataclass(frozen=True, slots=True)
class EventFilters:
    categoria_id: int | None = None
    search: str | None = None
