"""Ruta interna POST /internal/factura: solo Compras, autenticada por X-Service-Token."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from src.features.issue_invoice.handler import IssueInvoiceHandler
from src.features.issue_invoice.schema import issue_response, parse_issue_invoice_request
from src.web.security import SERVICE_TOKEN_HEADER, require_service_token


def create_issue_invoice_blueprint(
    handler: IssueInvoiceHandler, service_token: str | None
) -> Blueprint:
    blueprint = Blueprint("issue_invoice", __name__)

    @blueprint.post("/internal/factura")
    def issue_invoice():
        require_service_token(service_token, request.headers.get(SERVICE_TOKEN_HEADER))
        snapshot = parse_issue_invoice_request(request.get_json(silent=True))
        outcome = handler.execute(snapshot)
        status = 201 if outcome.created else 200
        return jsonify(issue_response(outcome)), status

    return blueprint
