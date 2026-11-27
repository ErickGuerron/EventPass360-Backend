"""Reglas de acceso a facturas: propietario o ADMIN (RBAC y propiedad, §5 y §6)."""

from __future__ import annotations

from src.domain.billing.records import InvoiceSummary

ADMIN_ROLE = "ADMIN"


def is_administrator(role: str) -> bool:
    return role == ADMIN_ROLE


def can_read_invoice(invoice: InvoiceSummary, *, user_id: int, is_admin: bool) -> bool:
    return is_admin or invoice.usuario_id == user_id
