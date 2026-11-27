"""Contrato de GET /api/factura: filtro opcional por compra y paginación acotada."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from eventpass_common.errors import BadRequestError
from eventpass_common.pagination import Page, PageRequest, parse_page_request
from src.domain.billing.records import InvoiceSummary


def parse_list_filters(args: Mapping[str, str]) -> tuple[int | None, PageRequest]:
    compra_id = _optional_positive_int(args.get("compra_id"), "compra_id")
    page = parse_page_request(args.get("page"), args.get("page_size"))
    return compra_id, page


def list_response(page: Page[InvoiceSummary]) -> dict[str, Any]:
    return {
        "items": [_summary_json(item) for item in page.items],
        "total": page.total,
        "page": page.page,
        "page_size": page.page_size,
        "has_next": page.has_next,
    }


def _summary_json(summary: InvoiceSummary) -> dict[str, Any]:
    return {
        "id": summary.id,
        "compra_id": summary.compra_id,
        "usuario_id": summary.usuario_id,
        "numero": summary.numero,
        "fecha": summary.fecha.isoformat(timespec="seconds"),
        "estado": summary.estado,
    }


def _optional_positive_int(raw: str | None, field: str) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        value = int(raw)
    except ValueError as error:
        raise BadRequestError(f"{field} debe ser un entero") from error
    if value < 1:
        raise BadRequestError(f"{field} debe ser mayor o igual a 1")
    return value
