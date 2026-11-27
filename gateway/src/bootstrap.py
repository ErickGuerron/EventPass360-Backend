"""Composición del API Gateway: rutas explícitas, cliente HTTP único y health propio."""

from __future__ import annotations

from collections.abc import Mapping

import httpx
from eventpass_common.config import ServiceSettings, load_service_settings
from eventpass_common.flask_app import create_flask_app
from eventpass_common.health import create_health_blueprint
from flask import Flask, Response, g, request

from src.config import load_upstream_urls
from src.cors import install_cors, load_allowed_origins
from src.proxy import UpstreamProxy
from src.routes import PUBLIC_ROUTES, PublicRoute

SERVICE_NAME = "gateway"
DEFAULT_PORT = 3000
UPSTREAM_TIMEOUT = httpx.Timeout(connect=2.0, read=5.0, write=5.0, pool=2.0)


def create_app(
    settings: ServiceSettings | None = None,
    upstream_urls: Mapping[str, str] | None = None,
    transport: httpx.BaseTransport | None = None,
    allowed_origins: frozenset[str] | None = None,
) -> Flask:
    resolved_settings = settings or load_service_settings(SERVICE_NAME, DEFAULT_PORT)
    urls = dict(upstream_urls) if upstream_urls is not None else load_upstream_urls()
    app = create_flask_app(resolved_settings)
    install_cors(app, allowed_origins if allowed_origins is not None else load_allowed_origins())
    client = httpx.Client(timeout=UPSTREAM_TIMEOUT, transport=transport, follow_redirects=False)
    proxy = UpstreamProxy(urls, client)
    _register_public_routes(app, proxy)
    # El gateway no depende de la disponibilidad de los upstreams para declararse listo.
    app.register_blueprint(create_health_blueprint(SERVICE_NAME))
    return app


def _register_public_routes(app: Flask, proxy: UpstreamProxy) -> None:
    for index, route in enumerate(PUBLIC_ROUTES):
        app.add_url_rule(
            route.rule,
            endpoint=f"public_route_{index}",
            view_func=_build_view(proxy, route),
            methods=list(route.methods),
        )


def _build_view(proxy: UpstreamProxy, route: PublicRoute):
    def view(**_path_params: object) -> Response:
        result = proxy.forward(
            upstream=route.upstream,
            method=request.method,
            path=request.path,
            query=list(request.args.items(multi=True)),
            body=request.get_data(),
            incoming_headers={key.lower(): value for key, value in request.headers.items()},
            request_id=g.request_id,
        )
        response = Response(result.body, status=result.status_code)
        for name, value in result.headers.items():
            response.headers[name] = value
        return response

    return view
