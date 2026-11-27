"""Salida de ``up``: URL de cada servicio listo y aviso cuando falta el .env raíz."""

from __future__ import annotations

import io
from pathlib import Path

from orchestrator.cli import _print_results, _service_urls, _warn_without_root_env
from orchestrator.services import DEFAULT_SERVICES_SPEC, load_services
from orchestrator.state import Paths


def _item(service: str, result: str, *, ok: bool = True, detail: str | None = None) -> dict:
    return {"service": service, "result": result, "detail": detail, "ok": ok}


def test_listo_service_prints_its_url() -> None:
    out = io.StringIO()
    urls = {"compras": "http://127.0.0.1:5000"}

    code = _print_results([_item("compras", "listo")], out, urls=urls)

    assert code == 0
    assert out.getvalue() == "compras: listo — http://127.0.0.1:5000\n"


def test_failed_service_prints_detail_and_no_url() -> None:
    out = io.StringIO()
    urls = {"eventos": "http://127.0.0.1:5002"}

    code = _print_results(
        [_item("eventos", "error", ok=False, detail="no quedó listo en 40 s")],
        out,
        urls=urls,
    )

    assert code == 1
    assert out.getvalue() == "eventos: error — no quedó listo en 40 s\n"


def test_print_results_without_urls_keeps_previous_output() -> None:
    out = io.StringIO()

    _print_results([_item("compras", "listo")], out)

    assert out.getvalue() == "compras: listo\n"


def test_gateway_url_uses_port_from_root_env(tmp_path: Path) -> None:
    services = load_services(DEFAULT_SERVICES_SPEC, tmp_path)

    urls = _service_urls(services, {"GATEWAY_PORT": "3000"})

    assert urls["gateway"] == "http://127.0.0.1:3000"
    assert urls["compras"] == "http://127.0.0.1:5000"


def test_warns_when_root_env_is_missing(tmp_path: Path) -> None:
    out = io.StringIO()

    _warn_without_root_env(Paths(tmp_path), out)

    assert "no existe" in out.getvalue()
    assert "gateway/.env" in out.getvalue()


def test_no_warning_when_root_env_exists(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("LOG_LEVEL=INFO\n", encoding="utf-8")
    out = io.StringIO()

    _warn_without_root_env(Paths(tmp_path), out)

    assert out.getvalue() == ""


def test_status_shows_url_only_for_listo_services() -> None:
    from orchestrator.cli import _format_status

    urls = {"compras": "http://127.0.0.1:5000", "eventos": "http://127.0.0.1:5002"}
    listo = {"service": "compras", "estado": "listo", "pid": 1, "puerto": 5000, "detalle": ""}
    error = {"service": "eventos", "estado": "error", "pid": None, "puerto": 5002, "detalle": "x"}

    assert _format_status(listo, urls=urls).endswith("http://127.0.0.1:5000")
    assert "http://" not in _format_status(error, urls=urls)
