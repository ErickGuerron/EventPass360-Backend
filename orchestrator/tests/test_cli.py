"""Contrato de línea de comandos: nombres, argumentos y entrada manage.py."""

from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pytest

from orchestrator.cli import main
from orchestrator.processes import hidden_console_kwargs

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_help_lists_the_mandatory_commands() -> None:
    out = io.StringIO()
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"], out=out)

    assert excinfo.value.code == 0
    text = out.getvalue()
    for command in ("up", "down", "status", "start", "stop", "restart", "logs", "health"):
        assert command in text


def test_unknown_service_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["start", "facturas-inexistente"], out=io.StringIO())

    assert excinfo.value.code == 2


def test_logs_lines_must_be_a_positive_integer() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["logs", "eventos", "--lines", "0"], out=io.StringIO())

    assert excinfo.value.code == 2


def test_manage_py_is_the_entry_point_and_prints_help() -> None:
    result = subprocess.run(
        [sys.executable, "manage.py", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        stdin=subprocess.DEVNULL,
        **hidden_console_kwargs(),
    )

    assert result.returncode == 0, result.stderr
    assert "up" in result.stdout
    assert "health" in result.stdout
