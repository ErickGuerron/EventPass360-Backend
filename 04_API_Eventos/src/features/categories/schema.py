"""Contrato de entrada y salida de categorías."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.domain.estados import ESTADOS_GENERALES
from src.features.categories.model import Category
from src.validation import as_enum, as_text, reject_unknown_fields, require_changes

MAX_NOMBRE_LENGTH = 80
THEME_KEYS = frozenset(
    {"electric_night", "sunset_horizon", "hyper_lime_pulse", "holographic_vapor"}
)
_CREATABLE_FIELDS = frozenset({"nombre", "theme_key"})
_UPDATABLE_FIELDS = frozenset({"nombre", "estado", "theme_key"})


def _theme_key(value: object) -> str | None:
    """JSON null limpia el tema (paleta neutral); cualquier otro valor debe estar en THEME_KEYS."""
    if value is None:
        return None
    return as_enum(value, "theme_key", THEME_KEYS)


def parse_create(body: Mapping[str, Any]) -> dict[str, str | None]:
    """Devuelve nombre y tema validados; el estado inicial es siempre ACTIVO."""
    reject_unknown_fields(body, _CREATABLE_FIELDS)
    return {
        "nombre": as_text(body.get("nombre"), "nombre", max_length=MAX_NOMBRE_LENGTH),
        "theme_key": _theme_key(body.get("theme_key")),
    }


def parse_update(body: Mapping[str, Any]) -> dict[str, str | None]:
    reject_unknown_fields(body, _UPDATABLE_FIELDS)
    changes: dict[str, str | None] = {}
    if "nombre" in body:
        changes["nombre"] = as_text(body["nombre"], "nombre", max_length=MAX_NOMBRE_LENGTH)
    if "estado" in body:
        changes["estado"] = as_enum(body["estado"], "estado", ESTADOS_GENERALES)
    if "theme_key" in body:
        changes["theme_key"] = _theme_key(body["theme_key"])
    require_changes(changes)
    return changes


def category_json(category: Category) -> dict[str, Any]:
    return {
        "id": category.id,
        "nombre": category.nombre,
        "estado": category.estado,
        "theme_key": category.theme_key,
    }
