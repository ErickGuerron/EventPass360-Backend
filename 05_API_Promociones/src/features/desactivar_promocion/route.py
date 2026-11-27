"""Ruta de baja: DELETE /api/promociones/<id> (solo ADMIN). Baja lógica, 204 sin cuerpo."""

from __future__ import annotations

from flask import Flask, Response, request
from src.dependencies import PromocionesDependencias
from src.features.desactivar_promocion.handler import desactivar_promocion
from src.security.acceso import exigir_admin


def register(app: Flask, deps: PromocionesDependencias) -> None:
    @app.delete("/api/promociones/<int:promocion_id>")
    def desactivar(promocion_id: int):
        exigir_admin(request.headers.get("Authorization"), deps.verificador)
        desactivar_promocion(deps.repositorio, promocion_id)
        return Response(status=204)
