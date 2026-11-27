"""Canal de control del supervisor: HTTP solo en 127.0.0.1, puerto efímero y token obligatorio.

No se publica por el gateway ni escucha en otra interfaz. Cada petición debe presentar el token
en ``Authorization: Bearer <token>`` o en ``X-Control-Token``.
"""

from __future__ import annotations

import hmac
import json
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from orchestrator.supervisor import Supervisor

CONTROL_HOST = "127.0.0.1"
TOKEN_HEADER = "X-Control-Token"
_ACTION_ROUTE = re.compile(r"^/v1/services/(?P<name>[a-z]+)/(?P<action>start|stop|restart)$")


class ControlUnavailable(RuntimeError):
    """El supervisor no responde o no hay canal de control registrado."""


def _outcome(outcome: Any) -> dict[str, object]:
    return {**asdict(outcome), "ok": outcome.ok}


def dispatch(supervisor: Supervisor, method: str, path: str) -> tuple[int, dict[str, Any], bool]:
    """Resuelve una petición ya autenticada. El tercer valor pide cerrar el supervisor."""
    if method == "GET" and path == "/v1/status":
        return 200, {"services": supervisor.snapshot()}, False
    if method == "POST" and path == "/v1/up":
        return 200, {"results": [_outcome(item) for item in supervisor.up()]}, False
    if method == "POST" and path == "/v1/down":
        results = supervisor.down()
        done = all(item.ok for item in results)
        return 200, {"results": [_outcome(item) for item in results]}, done
    match = _ACTION_ROUTE.match(path) if method == "POST" else None
    if match is None:
        return 404, {"error": "ruta inexistente"}, False
    name, action = match.group("name"), match.group("action")
    if name not in {service.name for service in supervisor.services}:
        return 404, {"error": "servicio desconocido"}, False
    operation = getattr(supervisor, action)
    return 200, {"result": _outcome(operation(name))}, False


def _make_handler(supervisor: Supervisor, token: str, on_shutdown: Callable[[], None]) -> type:
    expected = token.encode("utf-8")

    class ControlHandler(BaseHTTPRequestHandler):
        server_version = "EventPassOrchestrator"

        def log_message(self, _format: str, *_args: object) -> None:
            return

        def _presented_token(self) -> str:
            authorization = self.headers.get("Authorization", "")
            if authorization.startswith("Bearer "):
                return authorization[len("Bearer ") :]
            return self.headers.get(TOKEN_HEADER, "")

        def _respond(self, code: int, body: Mapping[str, Any]) -> None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _route(self, method: str) -> None:
            presented = self._presented_token().encode("utf-8")
            if not hmac.compare_digest(presented, expected):
                self._respond(401, {"error": "no autorizado"})
                return
            code, body, shutdown_after = dispatch(supervisor, method, self.path.split("?")[0])
            self._respond(code, body)
            if shutdown_after:
                supervisor.shutdown_requested.set()
                on_shutdown()

        def do_GET(self) -> None:  # noqa: N802 - contrato de BaseHTTPRequestHandler
            self._route("GET")

        def do_POST(self) -> None:  # noqa: N802 - contrato de BaseHTTPRequestHandler
            self._route("POST")

    return ControlHandler


class ControlServer:
    """Servidor HTTP del supervisor. Escucha solo en loopback con un puerto efímero."""

    def __init__(self, supervisor: Supervisor, token: str) -> None:
        self._httpd = ThreadingHTTPServer(
            (CONTROL_HOST, 0), _make_handler(supervisor, token, self.shutdown_thread)
        )
        self._httpd.daemon_threads = True
        self.port = int(self._httpd.server_address[1])
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="orquestador-control", daemon=True
        )
        self._thread.start()

    def shutdown_thread(self) -> None:
        threading.Thread(target=self._httpd.shutdown, daemon=True).start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


class ControlClient:
    """Cliente del CLI. Ignora proxies del entorno: el canal es siempre loopback."""

    def __init__(self, port: int, token: str) -> None:
        self.port = port
        self._token = token
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(
        self, method: str, path: str, *, timeout: float = 5.0
    ) -> tuple[int, dict[str, Any]]:
        url = f"http://{CONTROL_HOST}:{self.port}{path}"
        request = urllib.request.Request(
            url,
            method=method,
            headers={"Authorization": f"Bearer {self._token}"},
            data=b"" if method == "POST" else None,
        )
        try:
            with self._opener.open(request, timeout=timeout) as response:
                return int(response.status), json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = json.loads(error.read().decode("utf-8") or "{}")
            return int(error.code), body
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise ControlUnavailable(f"sin respuesta del supervisor: {exc}") from exc
