"""Proceso falso: responde /health/live y /health/ready como un servicio real.

Uso: python fake_service.py <servicio>. Host y puerto llegan por <SERVICIO>_HOST y <SERVICIO>_PORT.
Ready responde 200 mientras exista ready.flag en el directorio de trabajo; si no, 503.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAME = sys.argv[1]
PREFIX = NAME.upper()
HOST = os.environ.get(f"{PREFIX}_HOST", "127.0.0.1")
PORT = int(os.environ[f"{PREFIX}_PORT"])


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - contrato de BaseHTTPRequestHandler
        if self.path == "/health/live":
            code = 200
        elif self.path == "/health/ready":
            code = 200 if os.path.exists("ready.flag") else 503
        else:
            code = 404
        body = json.dumps({"service": NAME}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), _Handler).serve_forever()
