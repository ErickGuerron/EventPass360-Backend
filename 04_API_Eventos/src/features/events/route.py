"""Rutas HTTP de eventos."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from src.features.events.handler import EventHandler
from src.features.events.schema import event_json, parse_create, parse_filters, parse_update
from src.web.auth import Authenticator
from src.web.http import page_payload, read_json_object, read_page_args

AUTHORIZATION_HEADER = "Authorization"


def create_events_blueprint(handler: EventHandler, authenticator: Authenticator) -> Blueprint:
    blueprint = Blueprint("eventos", __name__)

    @blueprint.get("/api/eventos")
    def list_events():
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        filters = parse_filters(request.args.get("categoria_id"), request.args.get("q"))
        page = handler.list(read_page_args(), filters)
        return jsonify(page_payload(page, event_json)), 200

    @blueprint.get("/api/eventos/<int:event_id>")
    def get_event(event_id: int):
        authenticator.authenticate(request.headers.get(AUTHORIZATION_HEADER))
        return jsonify(event_json(handler.get(event_id))), 200

    @blueprint.post("/api/eventos")
    def create_event():
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        values = parse_create(read_json_object())
        return jsonify(event_json(handler.create(values))), 201

    @blueprint.patch("/api/eventos/<int:event_id>")
    def update_event(event_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        changes = parse_update(read_json_object())
        return jsonify(event_json(handler.update(event_id, changes))), 200

    @blueprint.delete("/api/eventos/<int:event_id>")
    def deactivate_event(event_id: int):
        authenticator.require_admin(request.headers.get(AUTHORIZATION_HEADER))
        handler.deactivate(event_id)
        return Response(status=204)

    return blueprint
