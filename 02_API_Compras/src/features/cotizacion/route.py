"""Ruta HTTP de la cotización: autentica, autoriza por rol, valida y delega en el caso de uso."""

from __future__ import annotations

from collections.abc import Callable

from eventpass_common.auth import Principal, extract_bearer_token
from eventpass_common.errors import ForbiddenError
from eventpass_common.flask_app import current_request_id
from flask import Blueprint, jsonify, request
from src.features.cotizacion.handler import CotizarHandler
from src.features.cotizacion.ports import RequestContext
from src.features.cotizacion.schema import parse_quote_request, quote_response

COTIZACION_ROLE = "CLIENTE"
TokenVerifier = Callable[[str], Principal]


def create_cotizacion_blueprint(verify_token: TokenVerifier, handler: CotizarHandler) -> Blueprint:
    blueprint = Blueprint("cotizacion", __name__)

    @blueprint.post("/api/compras/cotizar")
    def cotizar():
        token = extract_bearer_token(request.headers.get("Authorization"))
        principal = verify_token(token)
        if principal.role != COTIZACION_ROLE:
            raise ForbiddenError()
        items = parse_quote_request(request.get_json(silent=True))
        quote = handler.cotizar(
            items, RequestContext(bearer_token=token, request_id=current_request_id())
        )
        return jsonify(quote_response(quote)), 200

    return blueprint
