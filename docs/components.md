# Inventario de componentes reutilizables: backend

Actualizar este archivo cuando se cree o cambie una API compartida (RNF-25).

## Backend: `shared_backend/eventpass_common`

| Módulo | Componente | Responsabilidad | Dependencias |
|---|---|---|---|
| `config.py` | `load_service_settings(service_name, default_port, env=None)` | Configuración tipada y validada por proceso (`<SERVICIO>_PORT`, `DATABASE_URL`, `JWT_*`). | ninguna |
| `config.py` | `ServiceSettings`, `ConfigurationError` | Contrato inmutable de configuración y error de arranque. | ninguna |
| `errors.py` | `ApiError` y subclases (`BadRequestError`, `UnauthorizedError`, `ForbiddenError`, `NotFoundError`, `ConflictError`, `TooManyRequestsError`, `UpstreamInvalidError`, `DependencyUnavailableError`, `DependencyTimeoutError`) | Errores HTTP con código estable; el código puede sobrescribirse (p. ej. `INSUFFICIENT_STOCK`). | ninguna |
| `errors.py` | `error_body(code, message, request_id)` | Cuerpo de error uniforme. | ninguna |
| `flask_app.py` | `create_flask_app(settings)`, `get_settings(app)`, `current_request_id()` | Fábrica base: logging JSON, `X-Request-ID`, manejo de errores sin detalles internos, depuración desactivada. | Flask, `config`, `errors`, `structured_logging` |
| `flask_app.py` | `SETTINGS_KEY`, `MAX_CONTENT_LENGTH_BYTES` | Constantes de configuración de aplicación (1 MiB por defecto). | — |
| `structured_logging.py` | `configure_logging(service, level)`, `JsonFormatter` | Logs JSON en una línea, idempotentes. | ninguna |
| `serving.py` | `serve(app)` | Arranque con Waitress (Windows y Linux), sin recargador. | Waitress, `flask_app` |
| `auth.py` | `JwtVerifier(public_key_pem, issuer, audience)`, `Principal`, `extract_bearer_token(header)` | Verificación de JWT con algoritmo fijado ES256 (ECDSA P-256), emisor, audiencia y claims obligatorios. No emite tokens. | PyJWT, `errors` |
| `db.py` | `create_database_engine(settings, url)`, `database_readiness(settings)`, `ReadinessCheck` | Engine SQLAlchemy con pool limitado, timeouts y `application_name`; comprobación de readiness que falla de forma controlada. | SQLAlchemy, `config` |
| `http_client.py` | `HttpTransport(base_url, default_headers, timeout, client)`, `TransportResponse` | Cliente genérico entre servicios. Traduce errores a `ApiError`; reintenta una sola vez solo si `retry_safe=True`. | httpx, `errors` |
| `pagination.py` | `parse_page_request(page, page_size)`, `PageRequest`, `Page[T]` | Paginación con límites (máximo 100) y `has_next`. | `errors` |
| `health.py` | `create_health_blueprint(service, readiness_checks)` | `/health`, `/health/live` y `/health/ready` (503 si alguna dependencia falla). | Flask, `db` |

## Gateway: `gateway/src`

| Módulo | Componente | Responsabilidad |
|---|---|---|
| `routes.py` | `PublicRoute`, `PUBLIC_ROUTES` | Lista blanca de rutas públicas; cualquier otra ruta responde 404 o 405. |
| `config.py` | `load_upstream_urls(env)`, `UPSTREAM_NAMES` | URLs internas por servicio (`<SERVICIO>_BASE_URL`), validadas. |
| `proxy.py` | `UpstreamProxy.forward(...)`, `ProxyResult` | Reenvío con cabeceras permitidas. Fallo de conexión → 503, timeout → 504, respuesta mal formada → 502. |
| `bootstrap.py` | `create_app(settings, upstream_urls, transport)` | Composición del gateway; `transport` permite pruebas sin red. |
