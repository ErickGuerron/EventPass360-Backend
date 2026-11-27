"""Lectura y validación de JWT_PRIVATE_KEY; solo el proceso de Usuarios posee la clave."""

from __future__ import annotations

from collections.abc import Mapping

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eventpass_common.config import ConfigurationError

_REQUIRED_CURVE = "secp256r1"


def load_jwt_private_key(source: Mapping[str, str]) -> str:
    """Devuelve el PEM EC P-256 de JWT_PRIVATE_KEY; falla cerrado sin revelar el valor."""
    raw = source.get("JWT_PRIVATE_KEY", "").strip()
    if not raw:
        raise ConfigurationError("JWT_PRIVATE_KEY es obligatoria para emitir tokens")
    pem = raw.replace("\\n", "\n")
    try:
        key = serialization.load_pem_private_key(pem.encode(), password=None)
    except (ValueError, TypeError) as exc:
        raise ConfigurationError("JWT_PRIVATE_KEY debe ser una clave privada PEM válida") from exc
    if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != _REQUIRED_CURVE:
        raise ConfigurationError("JWT_PRIVATE_KEY debe ser una clave EC P-256 (ES256)")
    return pem
