"""Contrato de entrada y salida de categorías."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.domain.estados import ESTADOS_GENERALES
from src.features.categories.model import Category
from src.validation import as_enum, as_text, reject_unknown_fields, require_changes

MAX_NOMBRE_LENGTH = 80
_UPDATABLE_FIELDS = frozenset({"nombre", "estado"})


def parse_create(body: Mapping[str, Any]) -> str:
    """Devuelve el nombre validado; el estado inicial es siempre ACTIVO."""
    reject_unknown_fields(body, {"nombre"})
    return as_text(body.get("nombre"), "nombre", max_length=MAX_NOMBRE_LENGTH)


def parse_update(body: Mapping[str, Any]) -> dict[str, str]:
    reject_unknown_fields(body, _UPDATABLE_FIELDS)
    changes: dict[str, str] = {}
    if "nombre" in body:
        changes["nombre"] = as_text(body["nombre"], "nombre", max_length=MAX_NOMBRE_LENGTH)
    if "estado" in body:
        changes["estado"] = as_enum(body["estado"], "estado", ESTADOS_GENERALES)
    require_changes(changes)
    return changes


def category_json(category: Category) -> dict[str, Any]:
    return {"id": category.id, "nombre": category.nombre, "estado": category.estado}
