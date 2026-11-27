"""Rutas HTTP de categorías: validan, autorizan y delegan en el caso de uso."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from src.features.categories.handler import CategoryHandler
from src.features.categories.schema import category_json, parse_create, parse_update
from src.web.auth import Authenticator
from src.web.http import page_payload, read_json_object, read_page_args

AUTHORIZATION_HEADER = "Authorization"


def create_categories_blueprint(
    handler: CategoryHandler, authenticator: Authenticator
) -> Blueprint:
    blueprint = Blueprint("categorias", __name__)

    @blueprint.get("/api/categorias")
    def list_categories():
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        page = handler.list(read_page_args())
        return jsonify(page_payload(page, category_json)), 200

    @blueprint.get("/api/categorias/<int:category_id>")
    def get_category(category_id: int):
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        return jsonify(category_json(handler.get(category_id))), 200

    @blueprint.post("/api/categorias")
    def create_category():
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        values = parse_create(read_json_object())
        return jsonify(category_json(handler.create(**values))), 201

    @blueprint.patch("/api/categorias/<int:category_id>")
    def update_category(category_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        changes = parse_update(read_json_object())
        return jsonify(category_json(handler.update(category_id, changes))), 200

    @blueprint.delete("/api/categorias/<int:category_id>")
    def deactivate_category(category_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        handler.deactivate(category_id)
        return Response(status=204)

    return blueprint
