"""Búsqueda por nombre: los comodines del usuario se escapan con un carácter de escape válido."""

from __future__ import annotations

from src.infrastructure.persistence.events_repository import LIKE_ESCAPE, escape_like


def test_like_escape_is_a_single_plain_character_valid_in_postgres_literals():
    # ESCAPE '\\' es un literal de dos caracteres en PostgreSQL y falla; '!' es seguro.
    assert LIKE_ESCAPE == "!"


def test_user_wildcards_and_the_escape_character_are_escaped():
    assert escape_like("50%_x!") == "50!%!_x!!"
