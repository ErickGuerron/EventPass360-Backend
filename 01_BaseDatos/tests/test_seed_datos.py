"""Datos semilla: forma y reglas de los datos ficticios (sin base de datos)."""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("argon2")
pytest.importorskip("psycopg")

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("seed_datos", ROOT / "scripts" / "seed_datos.py")
assert _spec is not None and _spec.loader is not None
seed = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = seed  # dataclass necesita el módulo registrado
_spec.loader.exec_module(seed)

APP_THEMES = {"electric_night", "sunset_horizon", "hyper_lime_pulse", "holographic_vapor"}


def test_roles_and_users_match_the_backend_role_names() -> None:
    assert seed.ROLES == ("ADMIN", "CLIENTE")
    assert {user.rol for user in seed.USERS} == set(seed.ROLES)


def test_users_are_fictitious_local_addresses() -> None:
    for user in seed.USERS:
        assert user.correo.endswith(".local")


def test_five_categories_with_unique_names_and_app_themes() -> None:
    names = [name for name, _ in seed.CATEGORIES]
    assert len(seed.CATEGORIES) == 5
    assert len(set(names)) == len(names)
    assert all(theme in APP_THEMES for _, theme in seed.CATEGORIES)


def test_exactly_one_category_has_no_events_for_the_empty_state() -> None:
    names = {name for name, _ in seed.CATEGORIES}
    used = {event.categoria for event in seed.EVENTS}
    assert used <= names
    assert names - used == {"Teatro"}


def test_every_event_is_active_with_valid_coordinates_and_offset_date() -> None:
    for event in seed.EVENTS:
        assert Decimal("-90") <= event.latitud <= Decimal("90")
        assert Decimal("-180") <= event.longitud <= Decimal("180")
        assert event.fecha.endswith(("-05:00", "+00:00"))


def test_event_names_are_unique_inside_their_category() -> None:
    keys = [(event.categoria, event.nombre) for event in seed.EVENTS]
    assert len(keys) == len(set(keys))


def test_each_event_gets_priced_ticket_types_with_stock() -> None:
    tipos = [tipo for tipo, _, _ in seed.TICKET_TYPES]
    assert len(tipos) == len(set(tipos))
    for _, precio, stock in seed.TICKET_TYPES:
        assert precio > 0
        assert stock >= 0


def test_promotion_tiers_match_rn_02_of_the_requirements() -> None:
    # RN-02: 1–2 = 0 %; 3–4 = 5 %; 5–9 = 10 %; 10 o más = 15 %.
    assert seed.PROMOTIONS == (
        (1, 2, Decimal("0.00")),
        (3, 4, Decimal("5.00")),
        (5, 9, Decimal("10.00")),
        (10, None, Decimal("15.00")),
    )


def test_promotion_ranges_do_not_overlap() -> None:
    upper = lambda maximo: float("inf") if maximo is None else maximo  # noqa: E731
    ranges = sorted((minimo, upper(maximo)) for minimo, maximo, _ in seed.PROMOTIONS)
    for (_, previous_max), (next_min, _) in zip(ranges, ranges[1:], strict=False):
        assert next_min > previous_max


def test_passwords_are_stored_only_as_argon2_hashes() -> None:
    digest = seed._HASHER.hash("contraseña-de-prueba-123")
    assert digest.startswith("$argon2")
    assert seed._HASHER.verify(digest, "contraseña-de-prueba-123")


def test_image_url_is_stable_per_event() -> None:
    assert seed.image_url("noche-electrica") == seed.image_url("noche-electrica")
    assert seed.image_url("noche-electrica") != seed.image_url("acustico-plaza")


def test_connection_url_requires_the_variable_and_drops_the_sqlalchemy_prefix() -> None:
    with pytest.raises(SystemExit):
        seed._connection_url("")
    assert seed._connection_url("postgresql+psycopg://u:p@h:5432/db").startswith("postgresql://")
