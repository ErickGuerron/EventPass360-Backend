"""Rutas HTTP de tipos de entrada y su lectura por evento."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from src.features.ticket_types.handler import TicketTypeHandler
from src.features.ticket_types.schema import parse_create, parse_update, ticket_type_json
from src.validation import parse_optional_int_arg
from src.web.auth import Authenticator
from src.web.http import page_payload, read_json_object, read_page_args

AUTHORIZATION_HEADER = "Authorization"


def create_ticket_types_blueprint(
    handler: TicketTypeHandler, authenticator: Authenticator
) -> Blueprint:
    blueprint = Blueprint("tipos_entrada", __name__)

    @blueprint.get("/api/tipos-entrada")
    def list_ticket_types():
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        evento_id = parse_optional_int_arg(request.args.get("evento_id"), "evento_id")
        page = handler.list(read_page_args(), evento_id)
        return jsonify(page_payload(page, ticket_type_json)), 200

    @blueprint.get("/api/tipos-entrada/<int:ticket_id>")
    def get_ticket_type(ticket_id: int):
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        return jsonify(ticket_type_json(handler.get(ticket_id))), 200

    @blueprint.post("/api/tipos-entrada")
    def create_ticket_type():
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        values = parse_create(read_json_object())
        return jsonify(ticket_type_json(handler.create(values))), 201

    @blueprint.patch("/api/tipos-entrada/<int:ticket_id>")
    def update_ticket_type(ticket_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        changes = parse_update(read_json_object())
        return jsonify(ticket_type_json(handler.update(ticket_id, changes))), 200

    @blueprint.delete("/api/tipos-entrada/<int:ticket_id>")
    def delete_ticket_type(ticket_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        handler.delete(ticket_id)
        return Response(status=204)

    @blueprint.get("/api/eventos/<int:event_id>/entradas")
    def list_event_entries(event_id: int):
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        page = handler.list_for_event(event_id, read_page_args())
        return jsonify(page_payload(page, ticket_type_json)), 200

    return blueprint
