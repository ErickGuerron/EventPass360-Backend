"""Utilidades HTTP de las rutas: lectura de JSON, paginación y respuestas paginadas."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from eventpass_common.errors import BadRequestError
from eventpass_common.pagination import Page, parse_page_request
from flask import Request, request

from src.validation import require_object

T = TypeVar("T")


def read_json_object(http_request: Request = request) -> dict[str, Any]:
    body = http_request.get_json(silent=True)
    if body is None:
        raise BadRequestError("Se esperaba un cuerpo JSON válido")
    return require_object(body)


def read_page_args(http_request: Request = request):
    return parse_page_request(http_request.args.get("page"), http_request.args.get("page_size"))


def page_payload(page: Page[T], to_json: Callable[[T], dict[str, Any]]) -> dict[str, Any]:
    return {
        "items": [to_json(item) for item in page.items],
        "total": page.total,
        "page": page.page,
        "page_size": page.page_size,
        "has_next": page.has_next,
    }
