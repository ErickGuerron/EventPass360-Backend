"""Ruta GET /api/factura: autenticación por JWT; el alcance lo decide el handler."""

from __future__ import annotations

from eventpass_common.auth import JwtVerifier
from flask import Blueprint, jsonify, request
from src.features.list_invoices.handler import ListInvoicesHandler
from src.features.list_invoices.schema import list_response, parse_list_filters
from src.web.security import authenticate


def create_list_invoices_blueprint(
    handler: ListInvoicesHandler, verifier: JwtVerifier | None
) -> Blueprint:
    blueprint = Blueprint("list_invoices", __name__)

    @blueprint.get("/api/factura")
    def list_invoices():
        principal = authenticate(verifier, request.headers.get("Authorization"))
        compra_id, page = parse_list_filters(request.args)
        result = handler.execute(principal, compra_id, page)
        return jsonify(list_response(result)), 200

    return blueprint
