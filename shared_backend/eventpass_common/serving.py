"""Arranque del proceso con Waitress (Windows y Linux), sin modo depuración ni recargador."""

from __future__ import annotations

from flask import Flask

from eventpass_common.flask_app import get_settings

WAITRESS_THREADS = 8


def serve(app: Flask) -> None:
    from waitress import serve as waitress_serve

    settings = get_settings(app)
    waitress_serve(app, host=settings.host, port=settings.port, threads=WAITRESS_THREADS)
