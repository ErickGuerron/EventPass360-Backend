"""Estado persistente del orquestador, rutas del directorio .orchestrator y locks de archivo."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from orchestrator.config import ENV_FILE_NAME

STATE_DIR_NAME = ".orchestrator"
STATE_VERSION = 1


class StateError(RuntimeError):
    """El estado persistido no se puede leer; se informa en vez de ignorarlo."""


class LockBusy(RuntimeError):
    """Otro proceso mantiene el lock."""


@dataclass(frozen=True)
class Paths:
    """Rutas derivadas de la raíz del backend. Todo lo generado vive en .orchestrator/."""

    root: Path

    @property
    def env_file(self) -> Path:
        return self.root / ENV_FILE_NAME

    @property
    def state_dir(self) -> Path:
        return self.root / STATE_DIR_NAME

    @property
    def logs_dir(self) -> Path:
        return self.state_dir / "logs"

    @property
    def state_file(self) -> Path:
        return self.state_dir / "state.json"

    @property
    def supervisor_lock(self) -> Path:
        return self.state_dir / "supervisor.lock"

    @property
    def up_lock(self) -> Path:
        return self.state_dir / "up.lock"

    def log_path(self, service: str) -> Path:
        return self.logs_dir / f"{service}.log"


@dataclass
class ServiceRecord:
    """Lo que el orquestador sabe de un proceso que arrancó. ``deliberate_stop`` bloquea
    auto-reinicio."""

    name: str
    pid: int | None = None
    identity: str | None = None
    command: list[str] = field(default_factory=list)
    host: str = "127.0.0.1"
    port: int = 0
    started_at: float | None = None
    ready_deadline: float | None = None
    deliberate_stop: bool = True
    last_error: str | None = None
    exit_code: int | None = None


@dataclass
class SupervisorRecord:
    pid: int | None = None
    identity: str | None = None
    control_port: int | None = None
    control_token: str | None = None
    running: bool = False


def _read_text_with_retry(path: Path) -> str:
    """En Windows un reemplazo atómico concurrente puede bloquear la lectura un instante."""
    for attempt in range(5):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.05)
    raise AssertionError("inalcanzable")


def read_state(paths: Paths) -> tuple[SupervisorRecord, dict[str, ServiceRecord]]:
    if not paths.state_file.exists():
        return SupervisorRecord(), {}
    try:
        raw = json.loads(_read_text_with_retry(paths.state_file))
        supervisor = SupervisorRecord(**raw["supervisor"])
        services = {name: ServiceRecord(**entry) for name, entry in raw.get("services", {}).items()}
    except (ValueError, KeyError, TypeError) as exc:
        raise StateError(f"estado ilegible en {paths.state_file}; revísalo o bórralo") from exc
    return supervisor, services


def write_state(
    paths: Paths,
    supervisor: SupervisorRecord,
    services: dict[str, ServiceRecord],
) -> None:
    """Escritura atómica: un archivo temporal y reemplazo. Nunca deja estado a medias."""
    paths.state_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": STATE_VERSION,
        "supervisor": asdict(supervisor),
        "services": {name: asdict(record) for name, record in services.items()},
    }
    temporary = paths.state_file.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(temporary, paths.state_file)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.05)


class FileLock:
    """Lock exclusivo de archivo, no bloqueante: flock en POSIX, msvcrt.locking en Windows."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    def try_acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def acquire(self, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while True:
            if self.try_acquire():
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.1)

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(self._fd, 0, os.SEEK_SET)
                msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(self._fd)
            self._fd = None

    def __enter__(self) -> FileLock:
        if not self.try_acquire():
            raise LockBusy(f"lock ocupado: {self.path.name}")
        return self

    def __exit__(self, *_exc: object) -> None:
        self.release()
