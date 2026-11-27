"""HTTP de POST /api/registro: parsea, delega en el caso de uso y responde 201."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from src.features.registro.handler import RegisterClientHandler
from src.features.registro.schema import parse_register_body
from src.ports import ROLE_CLIENT


def create_registro_blueprint(handler: RegisterClientHandler) -> Blueprint:
    blueprint = Blueprint("registro", __name__)

    @blueprint.post("/api/registro")
    def registrar():
        command = parse_register_body(request.get_json(silent=True))
        client = handler.execute(command)
        body = {
            "id": client.id,
            "nombre": client.nombre,
            "correo": client.correo,
            "rol": ROLE_CLIENT,
        }
        return jsonify(body), 201

    return blueprint
