"""Utilidades de prueba de Compras: claves ES256, tokens firmados y dobles de los puertos."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.errors import NotFoundError
from src.bootstrap import DEFAULT_PORT, SERVICE_NAME
from src.features.cotizacion.ports import RequestContext, TicketType

ISSUER = "eventpass-usuarios"
AUDIENCE = "eventpass-api"
TEST_CONTEXT = RequestContext(bearer_token="token-de-prueba", request_id=None)


def generate_key_pair() -> tuple[str, str]:
    """Par ECDSA P-256 en PEM (privada, pública) para firmar y verificar con ES256."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private_pem, public_pem


def make_token(private_pem: str, rol: str = "CLIENTE", sub: str = "7") -> str:
    now = dt.datetime.now(tz=dt.timezone.utc)
    claims = {
        "sub": sub,
        "rol": rol,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + dt.timedelta(minutes=30),
    }
    return jwt.encode(claims, private_pem, algorithm="ES256")


def make_settings(public_pem: str, extra: dict[str, str] | None = None) -> ServiceSettings:
    env = {"JWT_PUBLIC_KEY": public_pem, "JWT_ISSUER": ISSUER, "JWT_AUDIENCE": AUDIENCE}
    env.update(extra or {})
    return load_service_settings(SERVICE_NAME, DEFAULT_PORT, env=env)


def ticket(tipo_entrada_id: int, precio: str, stock: int) -> TicketType:
    return TicketType(tipo_entrada_id=tipo_entrada_id, precio=Decimal(precio), stock=stock)


class FakeTickets:
    """Doble del catálogo de Eventos: registra las consultas y falla como 404 si no existe."""

    def __init__(self, tickets: dict[int, TicketType] | None = None) -> None:
        self._tickets = tickets or {}
        self.requested_ids: list[int] = []

    def get_ticket_type(self, tipo_entrada_id: int, context: RequestContext) -> TicketType:
        self.requested_ids.append(tipo_entrada_id)
        found = self._tickets.get(tipo_entrada_id)
        if found is None:
            raise NotFoundError()
        return found


class FakeDiscounts:
    """Doble de Promociones con porcentajes falsos por cantidad total de entradas."""

    def __init__(self, percent_by_total: dict[int, str] | None = None) -> None:
        self._percent_by_total = percent_by_total or {}
        self.requested_totals: list[int] = []

    def percent_for(self, total_quantity: int, context: RequestContext) -> Decimal:
        self.requested_totals.append(total_quantity)
        return Decimal(self._percent_by_total.get(total_quantity, "0.00"))


def quote_body(*lines: tuple[int, Any]) -> dict[str, Any]:
    return {"items": [{"tipo_entrada_id": tipo, "cantidad": cantidad} for tipo, cantidad in lines]}
