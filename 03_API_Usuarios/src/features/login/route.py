"""HTTP de POST /api/login: responde 200 con el token Bearer emitido."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from src.features.login.handler import LoginHandler
from src.features.login.schema import parse_login_body


def create_login_blueprint(handler: LoginHandler) -> Blueprint:
    blueprint = Blueprint("login", __name__)

    @blueprint.post("/api/login")
    def login():
        command = parse_login_body(request.get_json(silent=True))
        issued = handler.execute(command)
        body = {
            "access_token": issued.access_token,
            "token_type": "Bearer",
            "expires_in": issued.expires_in,
        }
        return jsonify(body), 200

    return blueprint
