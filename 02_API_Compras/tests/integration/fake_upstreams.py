"""Servidor upstream falso (Eventos y Promociones) levantado en un hilo local con puerto efímero."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from flask import Flask, jsonify, request
from werkzeug.serving import make_server

SERVICE_TOKEN = "token-interno-de-prueba"


@dataclass
class UpstreamScript:
    """Comportamiento configurable y registro de peticiones recibidas."""

    tickets: dict[int, dict[str, Any]] = field(default_factory=dict)
    percent_by_total: dict[int, str] = field(default_factory=dict)
    events_body_override: str | None = None
    events_status_override: int | None = None
    received: list[dict[str, Any]] = field(default_factory=list)


def _build_app(script: UpstreamScript) -> Flask:
    app = Flask("upstream-falso")

    @app.get("/api/tipos-entrada/<int:tipo_id>")
    def ticket_type(tipo_id: int):
        script.received.append(
            {"path": request.path, "authorization": request.headers.get("Authorization")}
        )
        if script.events_status_override is not None:
            return jsonify(code="DEPENDENCY_UNAVAILABLE", message="Servicio no disponible"), (
                script.events_status_override
            )
        if script.events_body_override is not None:
            return script.events_body_override, 200, {"Content-Type": "text/plain"}
        ticket = script.tickets.get(tipo_id)
        if ticket is None:
            return jsonify(code="NOT_FOUND", message="Recurso inexistente"), 404
        return jsonify(ticket), 200

    @app.post("/internal/promociones/calcular")
    def calculate_discount():
        script.received.append(
            {"path": request.path, "service_token": request.headers.get("X-Service-Token")}
        )
        if request.headers.get("X-Service-Token") != SERVICE_TOKEN:
            return jsonify(code="UNAUTHORIZED", message="Token ausente"), 401
        total = request.get_json()["cantidad_total"]
        return jsonify(porcentaje=script.percent_by_total.get(total, "0.00")), 200

    return app


class RunningUpstream:
    """Servidor WSGI en un hilo; ``url`` apunta al puerto asignado por el sistema operativo."""

    def __init__(self, script: UpstreamScript) -> None:
        self.script = script
        self._server = make_server("127.0.0.1", 0, _build_app(script), threaded=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}"

    def __enter__(self) -> RunningUpstream:
        self._thread.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
