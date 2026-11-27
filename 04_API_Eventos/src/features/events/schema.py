"""Contrato de entrada y salida de eventos."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from eventpass_common.errors import BadRequestError

from src.domain.estados import ACTIVO, ESTADOS_GENERALES
from src.features.events.model import Event, EventFilters
from src.validation import (
    as_datetime,
    as_enum,
    as_integer,
    as_optional_text,
    as_text,
    parse_optional_int_arg,
    parse_optional_text_arg,
    reject_unknown_fields,
    require_changes,
)

MAX_SEARCH_LENGTH = 100
MAX_IMAGE_URL_LENGTH = 500
COORDINATE_STEP = Decimal("0.000001")
_IMAGE_SCHEMES = ("http://", "https://")
_REQUIRED_ON_CREATE = frozenset({"categoria_id", "nombre", "lugar", "fecha"})


def _image_url(value: object) -> str | None:
    url = as_optional_text(value, "imagen_url", max_length=MAX_IMAGE_URL_LENGTH)
    if url is not None and not url.lower().startswith(_IMAGE_SCHEMES):
        raise BadRequestError("imagen_url debe usar http o https")
    return url


COORDINATE_PAIR = frozenset({"latitud", "longitud"})
_COORDINATE_LIMITS = {"latitud": Decimal("90"), "longitud": Decimal("180")}


def _coordinate(value: object, name: str) -> Decimal | None:
    """Coordenada decimal en grados; null limpia el valor. Acepta número JSON o cadena decimal."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise BadRequestError(f"{name} debe ser un número en grados o nulo")
    try:
        degrees = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise BadRequestError(f"{name} debe ser un número en grados o nulo") from exc
    limit = _COORDINATE_LIMITS[name]
    if not -limit <= degrees <= limit:
        raise BadRequestError(f"{name} debe estar entre -{limit} y {limit}")
    return degrees.quantize(COORDINATE_STEP, rounding=ROUND_HALF_UP)


_PARSERS: dict[str, Callable[[object], Any]] = {
    "categoria_id": lambda v: as_integer(v, "categoria_id", minimum=1),
    "nombre": lambda v: as_text(v, "nombre", max_length=150),
    "descripcion": lambda v: as_optional_text(v, "descripcion", max_length=10000) or "",
    "lugar": lambda v: as_text(v, "lugar", max_length=200),
    "fecha": lambda v: as_datetime(v, "fecha"),
    "imagen_url": _image_url,
    "estado": lambda v: as_enum(v, "estado", ESTADOS_GENERALES),
    "latitud": lambda v: _coordinate(v, "latitud"),
    "longitud": lambda v: _coordinate(v, "longitud"),
}


def _require_coordinate_pair(body: Mapping[str, Any]) -> None:
    if len(COORDINATE_PAIR & set(body)) == 1:
        raise BadRequestError("latitud y longitud deben enviarse juntas")


def parse_create(body: Mapping[str, Any]) -> dict[str, Any]:
    reject_unknown_fields(body, _PARSERS)
    missing = sorted(_REQUIRED_ON_CREATE - set(body))
    if missing:
        raise BadRequestError(f"Campos obligatorios: {', '.join(missing)}")
    _require_coordinate_pair(body)
    values = {name: _PARSERS[name](body[name]) for name in body}
    values.setdefault("descripcion", "")
    values.setdefault("imagen_url", None)
    values.setdefault("estado", ACTIVO)
    values.setdefault("latitud", None)
    values.setdefault("longitud", None)
    return values


def parse_update(body: Mapping[str, Any]) -> dict[str, Any]:
    reject_unknown_fields(body, _PARSERS)
    _require_coordinate_pair(body)
    changes = {name: _PARSERS[name](body[name]) for name in body}
    require_changes(changes)
    return changes


def parse_filters(categoria_id: str | None, search: str | None) -> EventFilters:
    return EventFilters(
        categoria_id=parse_optional_int_arg(categoria_id, "categoria_id"),
        search=parse_optional_text_arg(search, "q", max_length=MAX_SEARCH_LENGTH),
    )


def event_json(event: Event) -> dict[str, Any]:
    return {
        "id": event.id,
        "categoria_id": event.categoria_id,
        "nombre": event.nombre,
        "descripcion": event.descripcion,
        "lugar": event.lugar,
        "fecha": event.fecha.isoformat(),
        "imagen_url": event.imagen_url,
        "estado": event.estado,
        "latitud": _as_json_degrees(event.latitud),
        "longitud": _as_json_degrees(event.longitud),
    }


def _as_json_degrees(value: Decimal | None) -> float | None:
    """Salida en grados para el mapa; no es dinero, así que float es aceptable aquí."""
    return float(value) if value is not None else None
