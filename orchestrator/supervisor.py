"""Supervisor persistente: arranca, detiene y observa solo los procesos que él lanza.

Reglas que hace cumplir: no reiniciar nunca un servicio detenido deliberadamente (CP-25), no
señalar PIDs cuya identidad no coincide (CP-26/CP-28), no duplicar servicios y registrar caídas
inesperadas sin reiniciarlas.
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from orchestrator import processes
from orchestrator.config import ConfigError, build_child_env, load_root_env
from orchestrator.control import ControlServer
from orchestrator.health import LIVE_PATH, READY_PATH, probe_status
from orchestrator.ports import is_port_free
from orchestrator.services import DEFAULT_SERVICES_SPEC, ServiceDef, load_services, services_by_name
from orchestrator.state import (
    FileLock,
    Paths,
    ServiceRecord,
    SupervisorRecord,
    read_state,
    write_state,
)

DEFAULT_READY_TIMEOUT = 40.0
DEFAULT_STOP_GRACE = 10.0
DEFAULT_MONITOR_INTERVAL = 1.0
PROBE_TIMEOUT = 1.0

Launcher = Callable[..., "subprocess.Popen[bytes]"]
Probe = Callable[..., "int | None"]


@dataclass(frozen=True)
class Outcome:
    """Resultado de una operación sobre un servicio. ``result`` es el texto que ve el operador."""

    service: str
    result: str
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.result != "error"


def derive_state(record: ServiceRecord, *, alive: bool, ready: int | None, now: float) -> str:
    """Estado observable: detenido, iniciando, listo, degradado o error."""
    if not alive:
        if record.last_error or not record.deliberate_stop:
            return "error"
        return "detenido"
    if ready == 200:
        return "listo"
    if record.last_error:
        return "error"
    if record.ready_deadline is not None and now < record.ready_deadline:
        return "iniciando"
    return "degradado"


class Supervisor:
    """Operaciones sobre los procesos gestionados. Persiste el estado en cada cambio."""

    def __init__(
        self,
        paths: Paths,
        services: Sequence[ServiceDef],
        *,
        env_loader: Callable[[], dict[str, str]] | None = None,
        launcher: Launcher | None = None,
        resolver: Callable[[int], int] | None = None,
        probe: Probe | None = None,
        ready_timeout: float = DEFAULT_READY_TIMEOUT,
        stop_grace: float = DEFAULT_STOP_GRACE,
        monitor_interval: float = DEFAULT_MONITOR_INTERVAL,
    ) -> None:
        self.paths = paths
        self.services = tuple(services)
        self._by_name = services_by_name(self.services)
        self.env_loader = env_loader or (lambda: load_root_env(paths.env_file))
        self.launcher: Launcher = launcher or processes.launch
        self.resolver: Callable[[int], int] = resolver or processes.resolve_worker
        self.probe: Probe = probe or probe_status
        self.ready_timeout = ready_timeout
        self.stop_grace = stop_grace
        self.monitor_interval = monitor_interval
        self.records: dict[str, ServiceRecord] = {
            service.name: ServiceRecord(name=service.name, port=service.default_port)
            for service in self.services
        }
        self.supervisor_record = SupervisorRecord()
        self.shutdown_requested = threading.Event()
        self._procs: dict[str, subprocess.Popen[bytes]] = {}
        self._ops = threading.RLock()
        self._mutex = threading.RLock()
        self._stop_monitor = threading.Event()
        self._monitor: threading.Thread | None = None

    # ----- estado -----------------------------------------------------------------------

    def load(self) -> None:
        """Carga el estado guardado y marca caídas ocurridas mientras no había supervisor."""
        supervisor, saved = read_state(self.paths)
        self.supervisor_record = supervisor
        for name, record in saved.items():
            if name in self.records:
                self.records[name] = record
        for record in self.records.values():
            if record.pid is None or record.deliberate_stop or record.exit_code is not None:
                continue
            if not processes.is_alive(record.pid, record.identity):
                record.exit_code = -1
                record.last_error = "terminó mientras no había supervisor activo"

    def persist(self) -> None:
        with self._mutex:
            write_state(self.paths, self.supervisor_record, self.records)

    def attach_control(self, port: int, token: str) -> None:
        with self._mutex:
            pid = os.getpid()
            self.supervisor_record = SupervisorRecord(
                pid=pid,
                identity=processes.identity_of(pid),
                control_port=port,
                control_token=token,
                running=True,
            )
            self.persist()

    def shutdown(self) -> None:
        self.stop_monitor()
        with self._mutex:
            self.supervisor_record.running = False
            self.persist()

    # ----- monitor (solo registra caídas; nunca reinicia) --------------------------------

    def start_monitor(self) -> None:
        def loop() -> None:
            while not self._stop_monitor.wait(self.monitor_interval):
                self.check_exits()

        self._monitor = threading.Thread(target=loop, name="orquestador-monitor", daemon=True)
        self._monitor.start()

    def stop_monitor(self) -> None:
        self._stop_monitor.set()
        if self._monitor is not None:
            self._monitor.join(timeout=5)

    def check_exits(self) -> None:
        """Registra servicios que murieron sin orden de detenerlos. No los relanza (CP-25,
        RNF-27)."""
        with self._mutex:
            for name, record in self.records.items():
                if record.pid is None or record.deliberate_stop or record.exit_code is not None:
                    continue
                if self._alive(name):
                    continue
                process = self._procs.pop(name, None)
                code = process.returncode if process is not None else None
                record.exit_code = code if code is not None else -1
                record.last_error = (
                    f"terminó inesperadamente (código {record.exit_code}); "
                    f"revisa .orchestrator/logs/{name}.log"
                )
                self.persist()

    # ----- operaciones -------------------------------------------------------------------

    def start(self, name: str) -> Outcome:
        service = self._by_name[name]
        with self._ops:
            record = self.records[name]
            if self._alive(name):
                return Outcome(name, "ya en ejecución")
            try:
                root_env = self.env_loader()
                env = build_child_env(service, root_env)
            except ConfigError as exc:
                return self._fail(name, str(exc))
            host, port = service.host(root_env), service.port(root_env)
            record.host, record.port = host, port
            if not is_port_free(host, port):
                return self._fail(
                    name,
                    f"puerto {port} ocupado por un proceso no gestionado; no se ha tocado",
                )
            args = [sys.executable, *service.entry]
            try:
                process = self.launcher(
                    args,
                    service.folder_path(self.paths.root),
                    env,
                    self.paths.log_path(name),
                )
            except Exception as exc:  # noqa: BLE001 - un fallo de lanzamiento no tumba a los demás
                return self._fail(name, f"no se pudo lanzar: {exc}")
            worker_pid = self.resolver(process.pid)
            with self._mutex:
                self._procs[name] = process
                record.pid = worker_pid
                record.identity = processes.identity_of(worker_pid)
                record.command = args
                record.started_at = time.time()
                record.ready_deadline = record.started_at + self.ready_timeout
                record.deliberate_stop = False
                record.last_error = None
                record.exit_code = None
                self.persist()
            if self._await_ready(process, host, port):
                with self._mutex:
                    record.ready_deadline = None
                    self.persist()
                return Outcome(name, "listo")
            return self._startup_failure(name, process)

    def _await_ready(self, process: subprocess.Popen[bytes], host: str, port: int) -> bool:
        deadline = time.monotonic() + self.ready_timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                return False
            if self.probe(host, port, READY_PATH, timeout=PROBE_TIMEOUT) == 200:
                return True
            time.sleep(0.25)
        return False

    def _startup_failure(self, name: str, process: subprocess.Popen[bytes]) -> Outcome:
        log = f".orchestrator/logs/{name}.log"
        with self._mutex:
            record = self.records[name]
            if process.poll() is not None:
                record.exit_code = process.returncode
                message = (
                    f"terminó con código {process.returncode} antes de quedar listo; revisa {log}"
                )
            else:
                message = f"no quedó listo en {self.ready_timeout:.0f} s; revisa {log}"
            record.last_error = message
            record.ready_deadline = None
            self.persist()
        return Outcome(name, "error", message)

    def stop(self, name: str) -> Outcome:
        with self._ops:
            record = self.records[name]
            with self._mutex:
                record.deliberate_stop = True
                self.persist()
            if not self._alive(name):
                with self._mutex:
                    record.last_error = None
                    self._procs.pop(name, None)
                    self.persist()
                return Outcome(name, "ya detenido")
            process = self._procs.get(name)
            result = processes.terminate(
                record.pid or 0, record.identity, None, grace=self.stop_grace
            )
            if result in ("terminated", "killed", "already_gone"):
                with self._mutex:
                    if process is not None:
                        record.exit_code = process.poll()
                    record.last_error = None
                    self._procs.pop(name, None)
                    self.persist()
                return Outcome(name, "detenido")
            message = (
                "la identidad del PID no coincide con la registrada; no se ha tocado"
                if result == "identity_mismatch"
                else "sigue en ejecución tras la terminación forzada"
            )
            return self._fail(name, message)

    def restart(self, name: str) -> Outcome:
        with self._ops:
            stopped = self.stop(name)
            if not stopped.ok:
                return stopped
            return self.start(name)

    def up(self) -> list[Outcome]:
        """Arranca en orden todos los servicios. Un fallo no aborta los demás (CP-22)."""
        results: list[Outcome] = []
        with self._ops:
            for service in self.services:
                try:
                    results.append(self.start(service.name))
                except Exception as exc:  # noqa: BLE001 - aislamiento por servicio
                    results.append(self._fail(service.name, f"error inesperado: {exc}"))
        return results

    def down(self) -> list[Outcome]:
        """Detiene todos los gestionados en orden inverso. El llamador decide si cierra el canal."""
        results: list[Outcome] = []
        with self._ops:
            for service in reversed(self.services):
                results.append(self.stop(service.name))
        return results

    def snapshot(self) -> list[dict[str, object]]:
        now = time.time()
        items: list[dict[str, object]] = []
        for service in self.services:
            record = self.records[service.name]
            alive = self._alive(service.name)
            live = ready = None
            if alive:
                live = self.probe(record.host, record.port, LIVE_PATH, timeout=PROBE_TIMEOUT)
                ready = self.probe(record.host, record.port, READY_PATH, timeout=PROBE_TIMEOUT)
            items.append(
                {
                    "service": service.name,
                    "estado": derive_state(record, alive=alive, ready=ready, now=now),
                    "pid": record.pid if alive else None,
                    "puerto": record.port,
                    "live": live,
                    "ready": ready,
                    "detalle": record.last_error or "",
                }
            )
        return items

    def _alive(self, name: str) -> bool:
        """Vivo según la identidad del intérprete real. El lanzador solo se consulta para
        cosechar."""
        record = self.records[name]
        launcher = self._procs.get(name)
        if launcher is not None:
            launcher.poll()
        if record.pid is None:
            return False
        return processes.is_alive(record.pid, record.identity)

    def _fail(self, name: str, message: str) -> Outcome:
        with self._mutex:
            self.records[name].last_error = message
            self.persist()
        return Outcome(name, "error", message)


def outcome_body(outcome: Outcome) -> dict[str, object]:
    return {**asdict(outcome), "ok": outcome.ok}


def serve(paths: Paths, services: Sequence[ServiceDef]) -> int:
    """Proceso supervisor: toma el lock, publica el canal de control y atiende hasta ``down``."""
    lock = FileLock(paths.supervisor_lock)
    if not lock.try_acquire():
        print("el supervisor ya está en ejecución", file=sys.stderr)
        return 1
    try:
        supervisor = Supervisor(paths, services)
        supervisor.load()
        token = secrets.token_urlsafe(32)
        server = ControlServer(supervisor, token)
        server.start()
        supervisor.attach_control(server.port, token)
        supervisor.start_monitor()
        try:
            while not supervisor.shutdown_requested.wait(0.5):
                pass
        finally:
            server.close()
            supervisor.shutdown()
    finally:
        lock.release()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orchestrator.supervisor")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--services", default=DEFAULT_SERVICES_SPEC)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    return serve(Paths(root), load_services(args.services, root))


if __name__ == "__main__":
    raise SystemExit(main())
