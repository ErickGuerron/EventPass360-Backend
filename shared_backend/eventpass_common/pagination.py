"""Paginación acotada y orden estable: petición validada y resultado tipado."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from eventpass_common.errors import BadRequestError

T = TypeVar("T")
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class PageRequest:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    items: Sequence[T]
    total: int
    page: int
    page_size: int

    @property
    def has_next(self) -> bool:
        return self.page * self.page_size < self.total


def parse_page_request(page: str | None, page_size: str | None) -> PageRequest:
    """Valida parámetros de consulta; valores fuera de rango son 400."""
    number = _parse_positive(page, default=1, name="page")
    size = _parse_positive(page_size, default=DEFAULT_PAGE_SIZE, name="page_size")
    if size > MAX_PAGE_SIZE:
        raise BadRequestError(f"page_size no puede superar {MAX_PAGE_SIZE}")
    return PageRequest(page=number, page_size=size)


def _parse_positive(raw: str | None, *, default: int, name: str) -> int:
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise BadRequestError(f"{name} debe ser un entero") from exc
    if value < 1:
        raise BadRequestError(f"{name} debe ser mayor o igual a 1")
    return value
