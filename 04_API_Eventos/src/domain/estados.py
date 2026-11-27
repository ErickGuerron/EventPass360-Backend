"""Estados generales de baja lógica (ACTIVO/INACTIVO), alineados con el CHECK de la BD."""

from __future__ import annotations

ACTIVO = "ACTIVO"
INACTIVO = "INACTIVO"
ESTADOS_GENERALES: frozenset[str] = frozenset({ACTIVO, INACTIVO})
