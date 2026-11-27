"""Rutas de consulta: GET /api/promociones (ADMIN, paginado) y GET /api/promociones/<id>."""

from __future__ import annotations

from eventpass_common.pagination import parse_page_request
from flask import Flask, jsonify, request
from src.contracts.promocion_json import promocion_a_json
from src.dependencies import PromocionesDependencias
from src.features.consultar_promociones.handler import listar_promociones, obtener_promocion
from src.security.acceso import exigir_admin


def register(app: Flask, deps: PromocionesDependencias) -> None:
    @app.get("/api/promociones")
    def listar():
        exigir_admin(request.headers.get("Authorization"), deps.verificador)
        pagina = parse_page_request(request.args.get("page"), request.args.get("page_size"))
        resultado = listar_promociones(deps.repositorio, pagina)
        return jsonify(
            {
                "items": [promocion_a_json(p) for p in resultado.items],
                "page": resultado.page,
                "page_size": resultado.page_size,
                "total": resultado.total,
                "has_next": resultado.has_next,
            }
        )

    @app.get("/api/promociones/<int:promocion_id>")
    def obtener(promocion_id: int):
        exigir_admin(request.headers.get("Authorization"), deps.verificador)
        promocion = obtener_promocion(deps.repositorio, promocion_id)
        return jsonify(promocion_a_json(promocion))
