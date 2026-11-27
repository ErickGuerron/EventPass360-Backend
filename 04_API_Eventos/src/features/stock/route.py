"""Rutas internas de stock. No se publican en el gateway; solo las invoca el servicio Compras."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from src.features.stock.handler import StockHandler
from src.features.stock.schema import parse_stock_command
from src.web.http import read_json_object
from src.web.internal_auth import SERVICE_TOKEN_HEADER, InternalServiceGuard


def create_stock_blueprint(handler: StockHandler, guard: InternalServiceGuard) -> Blueprint:
    blueprint = Blueprint("stock_interno", __name__)

    @blueprint.post("/internal/stock/descontar")
    def discount_stock():
        guard.require(request.headers.get(SERVICE_TOKEN_HEADER))
        command = parse_stock_command(read_json_object())
        return jsonify(handler.discount(command)), 200

    @blueprint.post("/internal/stock/reponer")
    def restock():
        guard.require(request.headers.get(SERVICE_TOKEN_HEADER))
        command = parse_stock_command(read_json_object())
        return jsonify(handler.restock(command)), 200

    return blueprint
