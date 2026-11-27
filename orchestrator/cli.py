"""CLI ``python manage.py <comando>``. Sin Flask: stdlib y el canal de control del supervisor."""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
from collections import deque
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, TextIO

from orchestrator.config import ConfigError, load_root_env, minimal_system_env
from orchestrator.control import ControlClient, ControlUnavailable
from orchestrator.health import DEFAULT_PROBE_TIMEOUT, LIVE_PATH, READY_PATH, probe_status
from orchestrator.processes import launch, resolve_worker
from orchestrator.services import (
    DEFAULT_SERVICES_SPEC,
    START_ORDER,
    ServiceDef,
    load_services,
)
from orchestrator.state import FileLock, LockBusy, Paths, StateError, read_state
from orchestrator.supervisor import Supervisor

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_PARENT = DEFAULT_ROOT
UP_LOCK_WAIT = 60.0
SPAWN_WAIT = 20.0
OPERATION_TIMEOUT = 150.0
UP_TIMEOUT = 900.0
DOWN_WAIT = 30.0
EXIT_OK, EXIT_FAILED, EXIT_ENVIRONMENT = 0, 1, 3


def _positive_int(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("debe ser un entero mayor que cero")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage.py",
        description="Orquestador local de EventPass 360: administra solo los procesos que arranca.",
    )
    parser.add_argument("--root", type=Path, default=None, help=argparse.SUPPRESS)
    parser.add_argument("--services", default=DEFAULT_SERVICES_SPEC, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", metavar="comando", required=True)
    commands.add_parser("up", help="arranca el supervisor y los servicios en orden")
    commands.add_parser("down", help="detiene los servicios gestionados y el supervisor")
    commands.add_parser("status", help="muestra el estado del supervisor y de cada servicio")
    commands.add_parser("health", help="consulta /health/live y /health/ready de cada servicio")
    for name, text in (
        ("start", "arranca un servicio"),
        ("stop", "detiene un servicio"),
        ("restart", "reinicia un servicio"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("service", choices=START_ORDER)
    logs = commands.add_parser("logs", help="muestra las últimas líneas del log de un servicio")
    logs.add_argument("service", choices=START_ORDER)
    logs.add_argument("--lines", type=_positive_int, default=50)
    return parser


def main(argv: Sequence[str] | None = None, *, out: TextIO | None = None) -> int:
    stream = out if out is not None else sys.stdout
    with contextlib.redirect_stdout(stream):
        args = build_parser().parse_args(argv)
    root = (args.root or DEFAULT_ROOT).resolve()
    try:
        return _execute(args, Paths(root), stream)
    except (ConfigError, StateError, ControlUnavailable, LockBusy) as exc:
        print(f"error: {exc}", file=stream)
        return EXIT_ENVIRONMENT


def _execute(args: argparse.Namespace, paths: Paths, out: TextIO) -> int:
    spec: str = args.services
    command: str = args.command
    if command == "up":
        return _cmd_up(paths, spec, out)
    if command == "down":
        return _cmd_down(paths, spec, out)
    if command == "status":
        return _cmd_status(paths, spec, out)
    if command == "health":
        return _cmd_health(paths, spec, out)
    if command == "logs":
        return _cmd_logs(paths, args.service, args.lines, out)
    return _cmd_service(paths, spec, out, command, args.service)


# ----- comandos -------------------------------------------------------------------------


def _cmd_up(paths: Paths, spec: str, out: TextIO) -> int:
    _warn_without_root_env(paths, out)
    client, created = _ensure_supervisor(paths, spec)
    if not created:
        print("supervisor ya en ejecución; no se duplica nada", file=out)
        return _cmd_status(paths, spec, out)
    _, body = client.request("POST", "/v1/up", timeout=UP_TIMEOUT)
    root_env = load_root_env(paths.env_file)
    urls = _service_urls(load_services(spec, paths.root), root_env)
    return _print_results(body["results"], out, urls=urls)


def _warn_without_root_env(paths: Paths, out: TextIO) -> None:
    """El orquestador solo lee backend/.env: sin él, los .env de cada servicio se ignoran."""
    if not paths.env_file.exists():
        print(
            f"aviso: no existe {paths.env_file}. El orquestador no lee gateway/.env ni los "
            ".env de cada servicio; se usan los valores por defecto (gateway en 3000).",
            file=out,
        )


def _service_urls(services: Sequence[ServiceDef], root_env: dict[str, str]) -> dict[str, str]:
    return {
        service.name: f"http://{service.host(root_env)}:{service.port(root_env)}"
        for service in services
    }


def _cmd_down(paths: Paths, spec: str, out: TextIO) -> int:
    if _supervisor_running(paths):
        _, body = _client(paths).request("POST", "/v1/down", timeout=OPERATION_TIMEOUT)
        if _print_results(body["results"], out) != EXIT_OK:
            return EXIT_FAILED
        if not _wait_supervisor_gone(paths):
            print("supervisor: sigue activo tras 'down'; revisa .orchestrator/logs", file=out)
            return EXIT_FAILED
        print("supervisor: detenido", file=out)
        return EXIT_OK

    def stop_all() -> list[dict[str, Any]]:
        supervisor = _local_supervisor(paths, spec)
        results = [_outcome_dict(item) for item in supervisor.down()]
        supervisor.persist()
        return results

    return _print_results(_with_local_lock(paths, stop_all), out)


def _cmd_status(paths: Paths, spec: str, out: TextIO) -> int:
    if _supervisor_running(paths):
        saved, _ = read_state(paths)
        _, body = _client(paths).request("GET", "/v1/status")
        print(f"supervisor: en ejecución (pid {saved.pid})", file=out)
        items = body["services"]
    else:
        print("supervisor: detenido", file=out)
        items = _local_supervisor(paths, spec).snapshot()
    urls = _service_urls(load_services(spec, paths.root), load_root_env(paths.env_file))
    for item in items:
        print(_format_status(item, urls=urls), file=out)
    return EXIT_OK


def _cmd_health(paths: Paths, spec: str, out: TextIO) -> int:
    root_env = load_root_env(paths.env_file)
    services = load_services(spec, paths.root)

    def check(service: ServiceDef) -> tuple[str, int | None, int | None]:
        host, port = service.host(root_env), service.port(root_env)
        return (
            service.name,
            probe_status(host, port, LIVE_PATH, timeout=DEFAULT_PROBE_TIMEOUT),
            probe_status(host, port, READY_PATH, timeout=DEFAULT_PROBE_TIMEOUT),
        )

    with ThreadPoolExecutor(max_workers=max(1, len(services))) as pool:
        rows = list(pool.map(check, services))
    for name, live, ready in rows:
        print(f"{name:<13} live={_code(live)} ready={_code(ready)}", file=out)
    return EXIT_OK if all(ready == 200 for _, _, ready in rows) else EXIT_FAILED


def _cmd_logs(paths: Paths, service: str, lines: int, out: TextIO) -> int:
    path = paths.log_path(service)
    if not path.exists():
        print(f"{service}: sin registros todavía", file=out)
        return EXIT_OK
    with path.open(encoding="utf-8", errors="replace") as handle:
        tail = deque(handle, maxlen=lines)
    for line in tail:
        out.write(line if line.endswith("\n") else line + "\n")
    return EXIT_OK


def _cmd_service(paths: Paths, spec: str, out: TextIO, action: str, service: str) -> int:
    if action == "stop" and not _supervisor_running(paths):

        def stop_one() -> dict[str, Any]:
            supervisor = _local_supervisor(paths, spec)
            outcome = _outcome_dict(supervisor.stop(service))
            supervisor.persist()
            return outcome

        return _print_results([_with_local_lock(paths, stop_one)], out)
    client, _created = _ensure_supervisor(paths, spec)
    _, body = client.request("POST", f"/v1/services/{service}/{action}", timeout=OPERATION_TIMEOUT)
    return _print_results([body["result"]], out)


# ----- supervisor ------------------------------------------------------------------------


def _supervisor_running(paths: Paths) -> bool:
    """Un supervisor vivo mantiene su lock; si podemos tomarlo, no hay ninguno."""
    lock = FileLock(paths.supervisor_lock)
    if lock.try_acquire():
        lock.release()
        return False
    return True


def _client(paths: Paths) -> ControlClient:
    saved, _ = read_state(paths)
    if not (saved.control_port and saved.control_token):
        raise ControlUnavailable("supervisor activo sin canal de control registrado")
    return ControlClient(saved.control_port, saved.control_token)


def _ensure_supervisor(paths: Paths, spec: str) -> tuple[ControlClient, bool]:
    """Devuelve el canal del supervisor, arrancándolo si no existe. El bool indica si lo creó."""
    lock = FileLock(paths.up_lock)
    if not lock.acquire(UP_LOCK_WAIT):
        raise ControlUnavailable("otro comando está arrancando el supervisor")
    try:
        if _supervisor_running(paths):
            return _client(paths), False
        return _spawn_supervisor(paths, spec), True
    finally:
        lock.release()


def _spawn_supervisor(paths: Paths, spec: str) -> ControlClient:
    args = [
        sys.executable,
        "-m",
        "orchestrator.supervisor",
        "--root",
        str(paths.root),
        "--services",
        spec,
    ]
    env = minimal_system_env(os.environ)
    env["PYTHONPATH"] = str(PACKAGE_PARENT)
    env["PYTHONUNBUFFERED"] = "1"
    process = launch(
        args,
        cwd=paths.root,
        env=env,
        log_path=paths.logs_dir / "supervisor.log",
    )
    worker_pid = resolve_worker(process.pid, timeout=SPAWN_WAIT)
    deadline = time.monotonic() + SPAWN_WAIT
    while time.monotonic() < deadline:
        code = process.poll()
        if code is not None:
            raise ControlUnavailable(
                f"el supervisor terminó con código {code}; revisa .orchestrator/logs/supervisor.log"
            )
        saved, _ = read_state(paths)
        if saved.pid == worker_pid and saved.running and saved.control_port and saved.control_token:
            client = ControlClient(saved.control_port, saved.control_token)
            if _answers(client):
                return client
        time.sleep(0.2)
    raise ControlUnavailable("el supervisor no quedó listo a tiempo")


def _answers(client: ControlClient) -> bool:
    try:
        status, _ = client.request("GET", "/v1/status")
    except ControlUnavailable:
        return False
    return status == 200


def _wait_supervisor_gone(paths: Paths) -> bool:
    lock = FileLock(paths.supervisor_lock)
    if not lock.acquire(DOWN_WAIT):
        return False
    lock.release()
    return True


def _local_supervisor(paths: Paths, spec: str) -> Supervisor:
    supervisor = Supervisor(paths, load_services(spec, paths.root))
    supervisor.load()
    return supervisor


def _with_local_lock(paths: Paths, action: Any) -> Any:
    """Operaciones locales sin supervisor: exclusión con cualquier arranque concurrente."""
    lock = FileLock(paths.up_lock)
    if not lock.acquire(UP_LOCK_WAIT):
        raise ControlUnavailable("otro comando está gestionando los procesos")
    try:
        return action()
    finally:
        lock.release()


# ----- salida ---------------------------------------------------------------------------


def _outcome_dict(outcome: Any) -> dict[str, Any]:
    return {
        "service": outcome.service,
        "result": outcome.result,
        "detail": outcome.detail,
        "ok": outcome.ok,
    }


def _print_results(
    results: list[dict[str, Any]], out: TextIO, *, urls: dict[str, str] | None = None
) -> int:
    failed = False
    for item in results:
        line = f"{item['service']}: {item['result']}"
        url = (urls or {}).get(item["service"])
        if item["ok"] and item["result"] == "listo" and url is not None:
            line += f" — {url}"
        if not item["ok"]:
            failed = True
            line += f" — {item['detail']}"
        print(line, file=out)
    return EXIT_FAILED if failed else EXIT_OK


def _format_status(item: dict[str, Any], *, urls: dict[str, str] | None = None) -> str:
    pid = item.get("pid")
    line = (
        f"{item['service']:<13}{item['estado']:<11} "
        f"pid={pid if pid is not None else '-'} puerto={item['puerto']}"
    )
    url = (urls or {}).get(item["service"])
    if item["estado"] == "listo" and url is not None:
        line += f"  {url}"
    if item.get("detalle"):
        line += f"  {item['detalle']}"
    return line


def _code(value: int | None) -> str:
    return str(value) if value is not None else "sin respuesta"
