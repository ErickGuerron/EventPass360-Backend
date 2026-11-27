"""Dependencias explícitas que reciben las rutas; las construye la composición en bootstrap."""

from __future__ import annotations

from dataclasses import dataclass

from eventpass_common.auth import JwtVerifier

from src.domain.promocion_repositorio import PromocionesRepositorio


@dataclass(frozen=True, slots=True)
class PromocionesDependencias:
    repositorio: PromocionesRepositorio
    verificador: JwtVerifier | None
    token_interno: str | None
