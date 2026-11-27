"""Validación de entrada: valores fuera de contrato responden 400 sin efectos."""

from __future__ import annotations

from decimal import Decimal

import pytest
from eventpass_common.errors import BadRequestError
from src.validation import (
    as_datetime,
    as_enum,
    as_integer,
    as_money,
    as_optional_text,
    as_text,
    parse_optional_int_arg,
    reject_unknown_fields,
    require_object,
)


@pytest.mark.parametrize("value", [0, -1, 1.5, "3", True, None])
def test_integer_rejects_zero_negative_fractional_strings_booleans_and_null(value):
    with pytest.raises(BadRequestError) as caught:
        as_integer(value, "cantidad", minimum=1)

    assert caught.value.status_code == 400
    assert "cantidad" in caught.value.message


def test_integer_accepts_positive_integer_and_respects_minimum():
    assert as_integer(3, "cantidad", minimum=1) == 3
    assert as_integer(0, "stock", minimum=0) == 0


@pytest.mark.parametrize("value", ["25.00", "0", "99999999.99", "10"])
def test_money_accepts_decimal_strings_and_integers(value):
    assert as_money(value, "precio") == Decimal(str(value))


@pytest.mark.parametrize("value", ["-1.00", "1.234", "abc", 25.5, True, "", "100000000000"])
def test_money_rejects_negative_excess_precision_floats_and_garbage(value):
    with pytest.raises(BadRequestError):
        as_money(value, "precio")


def test_text_is_trimmed_and_bounded():
    assert as_text("  Rock Fest  ", "nombre", max_length=150) == "Rock Fest"
    with pytest.raises(BadRequestError):
        as_text("   ", "nombre", max_length=150)
    with pytest.raises(BadRequestError):
        as_text("x" * 151, "nombre", max_length=150)
    with pytest.raises(BadRequestError):
        as_text(12, "nombre", max_length=150)


def test_optional_text_maps_blank_and_null_to_none():
    assert as_optional_text(None, "imagen_url", max_length=500) is None
    assert as_optional_text("   ", "imagen_url", max_length=500) is None


def test_datetime_requires_timezone_offset_and_accepts_zulu_suffix():
    assert as_datetime("2026-12-01T20:00:00Z", "fecha").utcoffset().total_seconds() == 0
    assert as_datetime("2026-12-01T20:00:00-05:00", "fecha").utcoffset().total_seconds() == -18000
    with pytest.raises(BadRequestError):
        as_datetime("2026-12-01T20:00:00", "fecha")
    with pytest.raises(BadRequestError):
        as_datetime("no es fecha", "fecha")


def test_enum_only_accepts_declared_states():
    assert as_enum("ACTIVO", "estado", frozenset({"ACTIVO", "INACTIVO"})) == "ACTIVO"
    with pytest.raises(BadRequestError):
        as_enum("BORRADO", "estado", frozenset({"ACTIVO", "INACTIVO"}))


def test_body_must_be_an_object_and_unknown_fields_are_rejected():
    with pytest.raises(BadRequestError):
        require_object(["no", "objeto"])
    with pytest.raises(BadRequestError) as caught:
        reject_unknown_fields({"nombre": "x", "evento_id": 1}, frozenset({"nombre"}))
    assert "evento_id" in caught.value.message


@pytest.mark.parametrize("raw", ["0", "-2", "abc", "1.5"])
def test_optional_query_id_rejects_non_positive_and_non_integer(raw):
    with pytest.raises(BadRequestError):
        parse_optional_int_arg(raw, "evento_id")


def test_optional_query_id_is_none_when_absent_and_parsed_when_present():
    assert parse_optional_int_arg(None, "evento_id") is None
    assert parse_optional_int_arg("42", "evento_id") == 42
