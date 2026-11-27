"""Concepto de dominio Categoría: entidad inmutable devuelta por el puerto de persistencia."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Category:
    id: int
    nombre: str
    estado: str
    theme_key: str | None = None
