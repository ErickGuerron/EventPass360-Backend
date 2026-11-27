"""Procesos: arranque sin shell, identidad por PID y terminación ordenada con comprobación de
identidad."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
_KILL_SIGNAL = getattr(signal, "SIGKILL", signal.SIGTERM)


def hidden_console_kwargs() -> dict[str, int]:
    """Flags de Windows para que ningún proceso hijo abra una consola visible.

    CREATE_NO_WINDOW sin DETACHED_PROCESS: con DETACHED_PROCESS el supervisor moría al
    arrancar (código 0xC000013A, verificado). En Linux no hay flags; ver ``launch``.
    """
    if sys.platform == "win32":
        return {"creationflags": CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW}
    return {}


def identity_of(pid: int) -> str | None:
    """Identificador de inicio del proceso (no reutilizable por otro con el mismo PID).

    Devuelve None si el proceso no existe o ya terminó. Linux: starttime de /proc.
    Windows: hora de creación vía GetProcessTimes; None si el código de salida no es STILL_ACTIVE.
    """
    if sys.platform == "win32":
        return _windows_identity(pid)
    return _posix_identity(pid)


def _posix_identity(pid: int) -> str | None:
    try:
        data = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return None
    fields = data[data.rfind(")") + 2 :].split()
    if not fields or fields[0] in ("Z", "X"):
        return None
    return fields[19]


def _windows_identity(pid: int) -> str | None:  # pragma: no cover - ejecutado solo en Windows
    import ctypes
    from ctypes import wintypes

    class FileTime(ctypes.Structure):
        _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:
            return None
        created, exited, kernel, user = FileTime(), FileTime(), FileTime(), FileTime()
        if not kernel32.GetProcessTimes(
            handle,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        ):
            return None
        return str((created.high << 32) | created.low)
    finally:
        kernel32.CloseHandle(handle)


def uses_venv_launcher() -> bool:
    """En un venv de Windows, ``python.exe`` es un lanzador que crea el intérprete real como hijo.

    Se detecta por prefijo: dentro de un venv ``sys.prefix`` difiere de ``sys.base_prefix``.
    (``sys.base_executable`` no sirve: en este intérprete vale None.)
    """
    if sys.platform != "win32":
        return False
    return sys.prefix != sys.base_prefix


def child_pids(pid: int) -> list[int]:
    """PIDs hijos directos de ``pid``."""
    if sys.platform == "win32":
        return _windows_child_pids(pid)
    children: list[int] = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            data = (entry / "stat").read_text(encoding="utf-8")
        except OSError:
            continue
        fields = data[data.rfind(")") + 2 :].split()
        if len(fields) > 1 and fields[1] == str(pid):
            children.append(int(entry.name))
    return children


def _windows_child_pids(pid: int) -> list[int]:  # pragma: no cover - ejecutado solo en Windows
    import ctypes
    from ctypes import wintypes

    class ProcessEntry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot is None or snapshot == wintypes.HANDLE(-1).value:
        return []
    children: list[int] = []
    try:
        entry = ProcessEntry()
        entry.dwSize = ctypes.sizeof(ProcessEntry)
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            # Solo intérpretes: un proceso de consola también engendra conhost.exe, que no cuenta.
            is_python = entry.szExeFile.lower().startswith("python")
            if entry.th32ParentProcessID == pid and entry.th32ProcessID != pid and is_python:
                children.append(int(entry.th32ProcessID))
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return children


def resolve_worker(launcher_pid: int, timeout: float = 15.0) -> int:
    """PID del intérprete que ejecuta el servicio. Fuera de un lanzador de venv es el mismo PID."""
    if not uses_venv_launcher():
        return launcher_pid
    deadline = time.monotonic() + timeout
    while True:
        children = child_pids(launcher_pid)
        if children:
            return children[0]
        if time.monotonic() >= deadline:
            return launcher_pid
        time.sleep(0.05)


def is_alive(pid: int, identity: str | None, popen: subprocess.Popen[bytes] | None = None) -> bool:
    """Vivo y con la identidad registrada. Un PID reutilizado por otro proceso cuenta como
    muerto."""
    if popen is not None:
        return popen.poll() is None
    if identity is None:
        return False
    return identity_of(pid) == identity


def launch(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
    log_path: Path,
) -> subprocess.Popen[bytes]:
    """Arranca un proceso con lista de argumentos (sin shell), sin consola visible.

    Linux: sesión propia (grupo de señales). Windows: grupo de procesos propio sin ventana.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, object] = hidden_console_kwargs() or {"start_new_session": True}
    with log_path.open("ab") as log:
        return subprocess.Popen(
            args,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            shell=False,
            close_fds=True,
            **kwargs,  # type: ignore[arg-type]
        )


def _send(pid: int, sig: int) -> None:
    try:
        if os.name == "posix" and os.getpgid(pid) == pid:
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        return


def _wait_gone(
    pid: int, identity: str | None, popen: subprocess.Popen[bytes] | None, timeout: float
) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        if not is_alive(pid, identity, popen):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


def terminate(
    pid: int,
    identity: str | None,
    popen: subprocess.Popen[bytes] | None = None,
    *,
    grace: float = 10.0,
    kill_wait: float = 5.0,
) -> str:
    """Termina el proceso registrado: SIGTERM, espera ``grace`` y SIGKILL solo si sigue vivo.

    Nunca señala un PID cuya identidad no coincide con la registrada. Devuelve:
    ``already_gone``, ``identity_mismatch``, ``terminated``, ``killed`` o ``still_running``.
    """
    if popen is None:
        current = identity_of(pid)
        if current is None:
            return "already_gone"
        if current != identity:
            return "identity_mismatch"
    elif popen.poll() is not None:
        return "already_gone"

    _signal_if_identity(pid, identity, popen, signal.SIGTERM)
    if _wait_gone(pid, identity, popen, grace):
        return "terminated"
    _signal_if_identity(pid, identity, popen, _KILL_SIGNAL)
    if _wait_gone(pid, identity, popen, kill_wait):
        return "killed"
    return "still_running"


def _signal_if_identity(
    pid: int, identity: str | None, popen: subprocess.Popen[bytes] | None, sig: int
) -> None:
    if popen is None and identity_of(pid) != identity:
        return
    _send(pid, sig)
