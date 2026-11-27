"""Rutas HTTP de compras: confirmar, listar y consultar, con autorización por rol y propiedad."""

from __future__ import annotations

from eventpass_common.auth import Principal, extract_bearer_token
from eventpass_common.errors import ForbiddenError, NotFoundError
from eventpass_common.flask_app import current_request_id
from flask import Blueprint, jsonify, request
from src.features.confirmar.handler import ConfirmarCompraHandler
from src.features.confirmar.ports import PurchaseRepository
from src.features.confirmar.schema import parse_purchase_request, purchase_response
from src.features.cotizacion.ports import RequestContext
from src.features.cotizacion.route import TokenVerifier

ROLE_CLIENT = "CLIENTE"
ROLE_ADMIN = "ADMIN"


def create_confirmar_blueprint(
    verify_token: TokenVerifier,
    handler: ConfirmarCompraHandler,
    purchases: PurchaseRepository,
) -> Blueprint:
    blueprint = Blueprint("confirmar", __name__)

    @blueprint.post("/api/compras")
    def confirmar():
        token = extract_bearer_token(request.headers.get("Authorization"))
        principal = verify_token(token)
        _require_role(principal, ROLE_CLIENT)
        solicitud_id, items = parse_purchase_request(request.get_json(silent=True))
        purchase, created = handler.confirmar(
            principal.user_id,
            solicitud_id,
            items,
            RequestContext(bearer_token=token, request_id=current_request_id()),
        )
        return jsonify(purchase_response(purchase)), (201 if created else 200)

    @blueprint.get("/api/compras")
    def listar():
        principal = _authenticate(verify_token)
        if principal.role == ROLE_ADMIN:
            found = purchases.list_all()
        else:
            _require_role(principal, ROLE_CLIENT)
            found = purchases.list_for_user(principal.user_id)
        return jsonify({"items": [purchase_response(item) for item in found]}), 200

    @blueprint.get("/api/compras/<int:compra_id>")
    def consultar(compra_id: int):
        principal = _authenticate(verify_token)
        purchase = purchases.get(compra_id)
        # Ajena o inexistente responden igual: no se revela si una compra de otro cliente existe.
        if purchase is None or not _can_read(principal, purchase.usuario_id):
            raise NotFoundError()
        return jsonify(purchase_response(purchase)), 200

    return blueprint


def _authenticate(verify_token: TokenVerifier) -> Principal:
    token = extract_bearer_token(request.headers.get("Authorization"))
    return verify_token(token)


def _require_role(principal: Principal, role: str) -> None:
    if principal.role != role:
        raise ForbiddenError()


def _can_read(principal: Principal, owner_id: int) -> bool:
    return principal.role == ROLE_ADMIN or principal.user_id == owner_id
