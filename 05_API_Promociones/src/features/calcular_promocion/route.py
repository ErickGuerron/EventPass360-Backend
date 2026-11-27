"""Ruta interna: POST /internal/promociones/calcular. Exige X-Service-Token (cierre seguro).

Contrato provisional: la especificación §8 nombra POST /api/promociones/calcular; este servicio
expone el cálculo solo en /internal hasta que se decida la ruta definitiva (decisión pendiente).
"""

from __future__ import annotations

from flask import Flask, jsonify, request
from src.dependencies import PromocionesDependencias
from src.domain.promocion import formatear_porcentaje
from src.features.calcular_promocion.handler import calcular_descuento
from src.features.calcular_promocion.schema import parse_cantidad_total
from src.security.acceso import exigir_token_interno

SERVICE_TOKEN_HEADER = "X-Service-Token"


def register(app: Flask, deps: PromocionesDependencias) -> None:
    @app.post("/internal/promociones/calcular")
    def calcular():
        exigir_token_interno(request.headers.get(SERVICE_TOKEN_HEADER), deps.token_interno)
        cantidad_total = parse_cantidad_total(request.get_json(silent=True))
        descuento = calcular_descuento(deps.repositorio, cantidad_total)
        return jsonify(
            {
                "porcentaje": formatear_porcentaje(descuento.porcentaje),
                "promocion_id": descuento.promocion_id,
            }
        )
