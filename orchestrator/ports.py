"""Comprobación de puertos libres antes de arrancar un servicio (CP-26)."""

from __future__ import annotations

import socket
import sys


def is_port_free(host: str, port: int) -> bool:
    """True si nadie escucha en host:port. Intenta el bind; no envía nada al puerto."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if sys.platform != "win32":
            # En Windows SO_REUSEADDR permitiría ocupar un puerto en uso; en Linux solo
            # evita fallos por TIME_WAIT sin permitir bind sobre un listener activo.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
        return True
