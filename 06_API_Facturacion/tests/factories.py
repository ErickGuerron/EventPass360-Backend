"""Datos ficticios y tokens de prueba para el servicio de Facturación."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from src.domain.billing.snapshot import InvoiceCustomer, InvoiceLine, InvoiceSnapshot

ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"
INTERNAL_TOKEN = "token-interno-de-prueba-0123456789"
ISSUED_AT = datetime(2026, 11, 27, 15, 30, tzinfo=timezone.utc)


def generate_key_pair() -> tuple[str, str]:
    """Genera un par ES256 ficticio: (clave privada PEM, clave pública PEM)."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    return private_pem, public_pem


def issue_token(private_pem: str, user_id: int, role: str, *, expires_in: int = 600) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "rol": role,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + expires_in,
    }
    return jwt.encode(claims, private_pem, algorithm="ES256")


def snapshot_payload(compra_id: int = 1001, usuario_id: int = 7) -> dict[str, Any]:
    """Cuerpo de POST /internal/factura del caso de referencia CP-04."""
    return {
        "compra_id": compra_id,
        "usuario_id": usuario_id,
        "cliente": {"nombre": "Ana Pérez", "correo": "ana@example.test"},
        "evento_lineas": [
            {
                "evento_nombre": "Rock Fest",
                "tipo_nombre": "General",
                "cantidad": 3,
                "precio_unitario": "25.00",
            }
        ],
        "subtotal": "75.00",
        "descuento": "3.75",
        "base_imponible": "71.25",
        "iva": "10.69",
        "total": "81.94",
    }


def snapshot(
    *,
    compra_id: int = 1001,
    usuario_id: int = 7,
    cliente_nombre: str = "Ana Pérez",
    subtotal: str = "75.00",
    descuento: str = "3.75",
    base_imponible: str = "71.25",
    iva: str = "10.69",
    total: str = "81.94",
    cantidad: int = 3,
    precio_unitario: str = "25.00",
) -> InvoiceSnapshot:
    """Snapshot de dominio; por defecto es el caso de referencia CP-04 (consistente)."""
    return InvoiceSnapshot(
        compra_id=compra_id,
        usuario_id=usuario_id,
        cliente=InvoiceCustomer(nombre=cliente_nombre, correo="ana@example.test"),
        lineas=(
            InvoiceLine(
                evento_nombre="Rock Fest",
                tipo_nombre="General",
                cantidad=cantidad,
                precio_unitario=Decimal(precio_unitario),
            ),
        ),
        subtotal=Decimal(subtotal),
        descuento=Decimal(descuento),
        base_imponible=Decimal(base_imponible),
        iva=Decimal(iva),
        total=Decimal(total),
    )
