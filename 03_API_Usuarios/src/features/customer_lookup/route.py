"""Ruta interna GET /internal/usuarios/<id>: solo servicios con X-Service-Token válido."""

from __future__ import annotations

from eventpass_common.internal_auth import SERVICE_TOKEN_HEADER, InternalServiceGuard
from flask import Blueprint, jsonify, request

from src.features.customer_lookup.handler import CustomerLookupHandler


def create_customer_lookup_blueprint(
    handler: CustomerLookupHandler,
    guard: InternalServiceGuard,
) -> Blueprint:
    blueprint = Blueprint("customer_lookup", __name__)

    @blueprint.get("/internal/usuarios/<int:usuario_id>")
    def get_customer(usuario_id: int):
        guard.require(request.headers.get(SERVICE_TOKEN_HEADER))
        profile = handler.get(usuario_id)
        return jsonify(
            {"usuario_id": profile.user_id, "nombre": profile.nombre, "correo": profile.correo}
        ), 200

    return blueprint
