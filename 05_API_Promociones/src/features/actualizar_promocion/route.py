"""Rutas de actualización: PATCH y PUT /api/promociones/<id> (solo ADMIN).

PUT acepta los mismos campos que PATCH: un campo omitido conserva su valor almacenado.
Esta decisión de contrato se documenta en README.
"""

from __future__ import annotations

from flask import Flask, jsonify, request
from src.contracts.promocion_json import parse_campos_promocion, promocion_a_json
from src.dependencies import PromocionesDependencias
from src.features.actualizar_promocion.handler import actualizar_promocion
from src.security.acceso import exigir_admin


def register(app: Flask, deps: PromocionesDependencias) -> None:
    @app.route("/api/promociones/<int:promocion_id>", methods=["PATCH", "PUT"])
    def actualizar(promocion_id: int):
        exigir_admin(request.headers.get("Authorization"), deps.verificador)
        cambios = parse_campos_promocion(request.get_json(silent=True), parcial=True)
        promocion = actualizar_promocion(deps.repositorio, promocion_id, cambios)
        return jsonify(promocion_a_json(promocion))
