"""Prueba end-to-end de la cotización con Compras, Eventos y Promociones reales.

Levanta tres procesos (Eventos 5002, Promociones 5003, Compras 5000) contra la base de pruebas
de Docker, cada uno con su rol de servicio. Los tokens se emiten aquí con una clave EC generada
en memoria (simula al servicio Usuarios, que aún no tiene emisor de login). Nada se escribe en el
repositorio: las claves viven solo en memoria y los logs en un directorio temporal.

Requisitos: 'test_db.py up' y 'test_db.py prepare' ejecutados (ver docs/pruebas-integracion.md).

    python scripts/e2e_cotizacion.py          # desde backend/
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

BACKEND = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND / "01_BaseDatos" / ".env.test"
HOST = "127.0.0.1"
DB_PORT = int(os.environ.get("TEST_DB_PORT", "5433"))
DB_NAME = "eventpass_test"
ISSUER = "eventpass360-usuarios"
AUDIENCE = "eventpass360-api"
READY_TIMEOUT_S = 40


@dataclass
class Service:
    name: str
    folder: str
    port: int
    env: dict[str, str]
    process: subprocess.Popen[bytes] | None = None


def _read_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in raw:
            key, _, value = raw.partition("=")
            values[key.strip()] = value.strip()
    return values


def _service_dsn(role: str, passwords: dict[str, str]) -> str:
    password = passwords[f"PASSWORD_{role.upper()}"]
    return f"postgresql+psycopg://{role}:{password}@{HOST}:{DB_PORT}/{DB_NAME}"


def _keys() -> tuple[str, str]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private_pem, public_pem


def _token(private_pem: str, user_id: int, role: str) -> str:
    now = datetime.now(tz=timezone.utc)
    claims = {
        "sub": str(user_id),
        "rol": role,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=30),
    }
    return jwt.encode(claims, private_pem, algorithm="ES256")


def _one_line(pem: str) -> str:
    return pem.strip().replace("\n", "\\n")


def _call(method: str, url: str, token: str | None = None, body: Any = None) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read()
            return response.status, _decode(raw)
    except urllib.error.HTTPError as error:
        return error.code, _decode(error.read())
    except (urllib.error.URLError, OSError) as error:
        # Sin respuesta (proceso aún arrancando o caído): no es un código HTTP.
        return 0, str(error)


def _decode(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


def _start(service: Service, log_dir: Path) -> None:
    # PYTHONUNBUFFERED: que el log tenga el error aunque el proceso muera de golpe.
    env = {**os.environ, **service.env, "PYTHONUNBUFFERED": "1"}
    log = open(log_dir / f"{service.name}.log", "wb")
    service.process = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=BACKEND / service.folder,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )


def _wait_ready(service: Service) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_S
    url = f"http://{HOST}:{service.port}/health/ready"
    last = None
    while time.monotonic() < deadline:
        if service.process and service.process.poll() is not None:
            raise SystemExit(f"{service.name} terminó con código {service.process.returncode}")
        status, last = _call("GET", url)
        if status == 200:
            return
        time.sleep(0.5)
    raise SystemExit(f"{service.name} no quedó listo en {READY_TIMEOUT_S}s (último: {last})")


def _dump_logs(log_dir: Path, lines: int = 60) -> None:
    """Muestra las últimas líneas de cada proceso: imprescindible para diagnosticar en CI."""
    for log in sorted(log_dir.glob("*.log")):
        print(f"--- últimas {lines} líneas de {log.name} ---")
        content = log.read_text(encoding="utf-8", errors="replace").splitlines()
        print("\n".join(content[-lines:]))


def _stop(service: Service) -> None:
    if service.process and service.process.poll() is None:
        service.process.terminate()
        try:
            service.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            service.process.kill()


def _reset_promociones(migrator_dsn: str) -> None:
    """Base de pruebas desechable: borra promociones previas para no chocar con los tramos."""
    with psycopg.connect(migrator_dsn.replace("+psycopg", ""), autocommit=True) as conn:
        conn.execute("DELETE FROM eventpass.promociones")


class Checks:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def expect(self, name: str, condition: bool, detail: str) -> None:
        self.results.append((name, condition, detail))
        marca = "PASS" if condition else "FAIL"
        print(f"  [{marca}] {name}: {detail}")

    @property
    def failed(self) -> bool:
        return any(not ok for _, ok, _ in self.results)


def main() -> int:
    passwords = _read_env_file()
    private_pem, public_pem = _keys()
    shared = {
        "LOG_LEVEL": "WARNING",
        "JWT_PUBLIC_KEY": _one_line(public_pem),
        "JWT_ISSUER": ISSUER,
        "JWT_AUDIENCE": AUDIENCE,
        "INTERNAL_SERVICE_TOKEN": secrets.token_urlsafe(32),
    }
    eventos_url = f"http://{HOST}:5002"
    promociones_url = f"http://{HOST}:5003"
    services = [
        Service(
            "eventos",
            "04_API_Eventos",
            5002,
            {
                **shared,
                "EVENTOS_PORT": "5002",
                "DATABASE_URL": _service_dsn("eventpass_eventos", passwords),
            },
        ),
        Service(
            "promociones",
            "05_API_Promociones",
            5003,
            {
                **shared,
                "PROMOCIONES_PORT": "5003",
                "DATABASE_URL": _service_dsn("eventpass_promociones", passwords),
            },
        ),
        Service(
            "compras",
            "02_API_Compras",
            5000,
            {
                **shared,
                "COMPRAS_PORT": "5000",
                "EVENTOS_BASE_URL": eventos_url,
                "PROMOCIONES_BASE_URL": promociones_url,
            },
        ),
    ]
    checks = Checks()
    log_dir = Path(tempfile.mkdtemp(prefix="ep360-e2e-"))
    print(f"Logs de los procesos: {log_dir}")
    try:
        _reset_promociones(_service_dsn("eventpass_migrator", passwords))
        for service in services:
            _start(service, log_dir)
        for service in services:
            _wait_ready(service)
        print("Servicios listos.")

        admin = _token(private_pem, 1, "ADMIN")
        client = _token(private_pem, 2, "CLIENTE")
        ids = _seed(admin, checks)
        _quote_checks(client, admin, ids, checks)

        print("Dependencia caída (Promociones detenido):")
        _stop(services[1])
        status, body = _call(
            "POST",
            f"http://{HOST}:5000/api/compras/cotizar",
            client,
            {"items": [{"tipo_entrada_id": ids["tipo"], "cantidad": 3}]},
        )
        checks.expect(
            "cotizar sin Promociones responde error de dependencia",
            status in (502, 503, 504),
            f"HTTP {status} {body.get('code') if isinstance(body, dict) else body}",
        )
    except BaseException:
        _dump_logs(log_dir)
        raise
    finally:
        for service in services:
            _stop(service)
    _summary(checks, log_dir)
    if checks.failed:
        _dump_logs(log_dir)
    return 1 if checks.failed else 0


def _seed(admin: str, checks: Checks) -> dict[str, int]:
    run = uuid.uuid4().hex[:8]
    print("Sembrando catálogo (Eventos y Promociones):")
    status, categoria = _call(
        "POST", f"http://{HOST}:5002/api/categorias", admin, {"nombre": f"e2e-{run}"}
    )
    categoria_id = categoria["id"] if status == 201 else None
    checks.expect("crear categoría", status == 201, f"HTTP {status}")
    status, evento = _call(
        "POST",
        f"http://{HOST}:5002/api/eventos",
        admin,
        {
            "categoria_id": categoria_id,
            "nombre": f"Rock Fest {run}",
            "descripcion": "Evento de prueba E2E",
            "lugar": "Auditorio",
            "fecha": "2027-03-01T20:00:00+00:00",
        },
    )
    evento_id = evento["id"] if status == 201 else None
    checks.expect("crear evento", status == 201, f"HTTP {status}")
    status, tipo = _call(
        "POST",
        f"http://{HOST}:5002/api/tipos-entrada",
        admin,
        {"evento_id": evento_id, "tipo": "General", "precio": "25.00", "stock": 100},
    )
    tipo_id = tipo["id"] if status == 201 else None
    checks.expect("crear tipo General 25.00 stock 100", status == 201, f"HTTP {status}")
    status, _ = _call(
        "POST",
        f"http://{HOST}:5003/api/promociones",
        admin,
        {"cantidad_min": 3, "cantidad_max": 4, "porcentaje": "5.00"},
    )
    checks.expect("crear promoción 3–4 al 5 %", status == 201, f"HTTP {status}")
    status, _ = _call(
        "POST",
        f"http://{HOST}:5003/api/promociones",
        admin,
        {"cantidad_min": 10, "cantidad_max": None, "porcentaje": "15.00"},
    )
    checks.expect("crear promoción 10 o más al 15 % (sin máximo)", status == 201, f"HTTP {status}")
    return {"tipo": tipo_id or 0, "tipo_inexistente": 999_999_999}


def _quote_checks(client: str, admin: str, ids: dict[str, int], checks: Checks) -> None:
    print("Cotización de referencia (CP-04):")
    url = f"http://{HOST}:5000/api/compras/cotizar"
    status, body = _call(
        "POST", url, client, {"items": [{"tipo_entrada_id": ids["tipo"], "cantidad": 3}]}
    )
    checks.expect("cotización 3 × 25.00 responde 200", status == 200, f"HTTP {status}")
    if status == 200:
        esperado = {
            "subtotal": "75.00",
            "descuento": "3.75",
            "base_imponible": "71.25",
            "iva": "10.69",
            "total": "81.94",
        }
        for campo, valor in esperado.items():
            checks.expect(
                f"{campo} = {valor}", body.get(campo) == valor, f"obtenido {body.get(campo)}"
            )

    print("Errores de autorización y validación:")
    cuerpo = {"items": [{"tipo_entrada_id": ids["tipo"], "cantidad": 3}]}
    status, _ = _call("POST", url, None, cuerpo)
    checks.expect("sin token responde 401", status == 401, f"HTTP {status}")
    status, _ = _call("POST", url, admin, cuerpo)
    checks.expect("rol ADMIN responde 403", status == 403, f"HTTP {status}")
    status, _ = _call(
        "POST", url, client, {"items": [{"tipo_entrada_id": ids["tipo"], "cantidad": 0}]}
    )
    checks.expect("cantidad 0 responde 400", status == 400, f"HTTP {status}")
    status, body = _call(
        "POST", url, client, {"items": [{"tipo_entrada_id": ids["tipo"], "cantidad": 101}]}
    )
    checks.expect(
        "stock insuficiente responde 409",
        status == 409 and isinstance(body, dict) and body.get("code") == "INSUFFICIENT_STOCK",
        f"HTTP {status}",
    )
    status, _ = _call(
        "POST",
        url,
        client,
        {"items": [{"tipo_entrada_id": ids["tipo_inexistente"], "cantidad": 1}]},
    )
    checks.expect("tipo inexistente responde 404", status == 404, f"HTTP {status}")


def _summary(checks: Checks, log_dir: Path) -> None:
    passed = sum(1 for _, ok, _ in checks.results if ok)
    total = len(checks.results)
    print(f"\nResultado E2E: {passed}/{total} comprobaciones correctas. Logs: {log_dir}")


if __name__ == "__main__":
    raise SystemExit(main())
