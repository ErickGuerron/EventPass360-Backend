"""Endpoints /health/live y /health/ready reutilizables por todos los procesos."""

from __future__ import annotations

import logging
from collections.abc import Mapping

from flask import Blueprint, jsonify

from eventpass_common.db import ReadinessCheck

logger = logging.getLogger("eventpass.health")


def create_health_blueprint(
    service_name: str,
    readiness_checks: Mapping[str, ReadinessCheck] | None = None,
) -> Blueprint:
    """Live indica proceso vivo; ready evalúa solo dependencias propias del servicio."""
    blueprint = Blueprint("health", __name__)
    checks = dict(readiness_checks or {})

    @blueprint.get("/health")
    @blueprint.get("/health/live")
    def live():
        return jsonify(status="ok", service=service_name), 200

    @blueprint.get("/health/ready")
    def ready():
        results = {name: _run_check(name, check) for name, check in checks.items()}
        is_ready = all(results.values())
        body = {
            "status": "ready" if is_ready else "not_ready",
            "service": service_name,
            "checks": results,
        }
        return jsonify(body), (200 if is_ready else 503)

    return blueprint


def _run_check(name: str, check: ReadinessCheck) -> bool:
    try:
        return bool(check())
    except Exception:  # noqa: BLE001 - una comprobación defectuosa no debe tumbar /health/ready
        logger.exception("Comprobación de readiness con error", extra={"check": name})
        return False
