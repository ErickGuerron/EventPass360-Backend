"""Contrato de POST /internal/factura: validación de forma y conversión a snapshot de dominio."""

from __future__ import annotations

import re
from typing import Any

from eventpass_common.errors import BadRequestError
from src.domain.billing.money import parse_amount
from src.domain.billing.records import IssueOutcome
from src.domain.billing.snapshot import InvoiceCustomer, InvoiceLine, InvoiceSnapshot

_TOP_LEVEL_FIELDS = frozenset(
    {
        "compra_id",
        "usuario_id",
        "cliente",
        "evento_lineas",
        "subtotal",
        "descuento",
        "base_imponible",
        "iva",
        "total",
    }
)
_CUSTOMER_FIELDS = frozenset({"nombre", "correo"})
_LINE_FIELDS = frozenset({"evento_nombre", "tipo_nombre", "cantidad", "precio_unitario"})
_EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_MAX_LINES = 200


def parse_issue_invoice_request(body: Any) -> InvoiceSnapshot:
    if not isinstance(body, dict):
        raise BadRequestError("El cuerpo debe ser un objeto JSON")
    _expect_exact_keys(body, _TOP_LEVEL_FIELDS, "factura")
    return InvoiceSnapshot(
        compra_id=_positive_int(body["compra_id"], "compra_id"),
        usuario_id=_positive_int(body["usuario_id"], "usuario_id"),
        cliente=_customer(body["cliente"]),
        lineas=_lines(body["evento_lineas"]),
        subtotal=parse_amount(body["subtotal"], "subtotal"),
        descuento=parse_amount(body["descuento"], "descuento"),
        base_imponible=parse_amount(body["base_imponible"], "base_imponible"),
        iva=parse_amount(body["iva"], "iva"),
        total=parse_amount(body["total"], "total"),
    )


def issue_response(outcome: IssueOutcome) -> dict[str, Any]:
    summary = outcome.summary
    return {
        "factura_id": summary.id,
        "compra_id": summary.compra_id,
        "numero": summary.numero,
        "fecha": summary.fecha.isoformat(timespec="seconds"),
        "estado": summary.estado,
    }


def _customer(raw: Any) -> InvoiceCustomer:
    if not isinstance(raw, dict):
        raise BadRequestError("cliente debe ser un objeto")
    _expect_exact_keys(raw, _CUSTOMER_FIELDS, "cliente")
    name = _bounded_text(raw["nombre"], "cliente.nombre", 120)
    email = _bounded_text(raw["correo"], "cliente.correo", 254)
    if not _EMAIL_PATTERN.fullmatch(email):
        raise BadRequestError("cliente.correo no es válido")
    return InvoiceCustomer(nombre=name, correo=email)


def _lines(raw: Any) -> tuple[InvoiceLine, ...]:
    if not isinstance(raw, list) or not raw or len(raw) > _MAX_LINES:
        raise BadRequestError("evento_lineas debe ser una lista no vacía de líneas")
    return tuple(_line(item) for item in raw)


def _line(raw: Any) -> InvoiceLine:
    if not isinstance(raw, dict):
        raise BadRequestError("cada línea debe ser un objeto")
    _expect_exact_keys(raw, _LINE_FIELDS, "línea")
    return InvoiceLine(
        evento_nombre=_bounded_text(raw["evento_nombre"], "evento_nombre", 150),
        tipo_nombre=_bounded_text(raw["tipo_nombre"], "tipo_nombre", 60),
        cantidad=_positive_int(raw["cantidad"], "cantidad"),
        precio_unitario=parse_amount(raw["precio_unitario"], "precio_unitario"),
    )


def _expect_exact_keys(raw: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    missing = allowed - raw.keys()
    unknown = raw.keys() - allowed
    if missing or unknown:
        raise BadRequestError(f"Campos inválidos en {context}")


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise BadRequestError(f"{field} debe ser un entero positivo")
    return value


def _bounded_text(value: Any, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise BadRequestError(f"{field} debe ser texto")
    text = value.strip()
    if not text or len(text) > max_length:
        raise BadRequestError(f"{field} debe tener entre 1 y {max_length} caracteres")
    return text
