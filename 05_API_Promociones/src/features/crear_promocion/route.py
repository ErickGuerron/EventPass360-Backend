"""Ruta de creación: POST /api/promociones (solo ADMIN)."""

from __future__ import annotations

from flask import Flask, jsonify, request
from src.contracts.promocion_json import parse_campos_promocion, promocion_a_json
from src.dependencies import PromocionesDependencias
from src.features.crear_promocion.handler import crear_promocion
from src.security.acceso import exigir_admin


def register(app: Flask, deps: PromocionesDependencias) -> None:
    @app.post("/api/promociones")
    def crear():
        exigir_admin(request.headers.get("Authorization"), deps.verificador)
        campos = parse_campos_promocion(request.get_json(silent=True), parcial=False)
        promocion = crear_promocion(deps.repositorio, campos)
        return jsonify(promocion_a_json(promocion)), 201
