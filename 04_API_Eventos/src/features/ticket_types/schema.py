"""Contrato de tipos de entrada: precio como cadena decimal con dos decimales (RN-05)."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from src.features.ticket_types.model import TicketType
from src.validation import (
    as_integer,
    as_money,
    as_text,
    reject_unknown_fields,
    require_changes,
)

MAX_TIPO_LENGTH = 60
_CENTS = Decimal("0.01")
_CREATE_FIELDS = frozenset({"evento_id", "tipo", "precio", "stock"})
_UPDATE_FIELDS = frozenset({"tipo", "precio", "stock"})


def parse_create(body: Mapping[str, Any]) -> dict[str, Any]:
    reject_unknown_fields(body, _CREATE_FIELDS)
    return {
        "evento_id": as_integer(body.get("evento_id"), "evento_id", minimum=1),
        "tipo": as_text(body.get("tipo"), "tipo", max_length=MAX_TIPO_LENGTH),
        "precio": as_money(body.get("precio"), "precio"),
        "stock": as_integer(body.get("stock"), "stock", minimum=0),
    }


def parse_update(body: Mapping[str, Any]) -> dict[str, Any]:
    reject_unknown_fields(body, _UPDATE_FIELDS)
    changes: dict[str, Any] = {}
    if "tipo" in body:
        changes["tipo"] = as_text(body["tipo"], "tipo", max_length=MAX_TIPO_LENGTH)
    if "precio" in body:
        changes["precio"] = as_money(body["precio"], "precio")
    if "stock" in body:
        changes["stock"] = as_integer(body["stock"], "stock", minimum=0)
    require_changes(changes)
    return changes


def format_money(amount: Decimal) -> str:
    return format(amount.quantize(_CENTS, rounding=ROUND_HALF_UP), "f")


def ticket_type_json(ticket: TicketType) -> dict[str, Any]:
    return {
        "id": ticket.id,
        "evento_id": ticket.evento_id,
        "tipo": ticket.tipo,
        "precio": format_money(ticket.precio),
        "stock": ticket.stock,
    }
