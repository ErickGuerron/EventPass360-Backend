"""Reglas puras de importes: parseo, redondeo y cuadre de totales (RN-05, RN-04, CP-04)."""

from decimal import Decimal

import pytest
from eventpass_common.errors import BadRequestError
from src.domain.billing.money import format_amount, parse_amount, round_money
from src.domain.billing.snapshot import validate_snapshot_totals
from tests.factories import snapshot


def test_round_money_rounds_half_up_to_cents():
    assert round_money(Decimal("10.6875")) == Decimal("10.69")
    assert round_money(Decimal("0.125")) == Decimal("0.13")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("25.00", "25.00"), ("75", "75.00"), ("0", "0.00"), ("71.25", "71.25")],
)
def test_parse_amount_accepts_plain_decimal_strings(raw, expected):
    assert format_amount(parse_amount(raw)) == expected


@pytest.mark.parametrize(
    "raw",
    ["25.001", "-1", "1e3", " 25", "25,00", "", "abc", "99999999999", "+5"],
)
def test_parse_amount_rejects_any_other_format(raw):
    with pytest.raises(BadRequestError):
        parse_amount(raw)


def test_reference_case_cp04_is_consistent():
    validate_snapshot_totals(snapshot())


@pytest.mark.parametrize(
    "overrides",
    [
        {"total": "81.95"},
        {"iva": "10.70"},
        {"base_imponible": "71.26"},
        {"subtotal": "75.01"},
        {"descuento": "3.76"},
        {"descuento": "76.00"},
        {"descuento": "-1.00"},
    ],
)
def test_altered_amounts_are_rejected(overrides):
    with pytest.raises(BadRequestError) as error:
        validate_snapshot_totals(snapshot(**overrides))
    assert error.value.code == "BAD_REQUEST"


def test_line_subtotal_must_match_quantity_times_unit_price():
    with pytest.raises(BadRequestError):
        validate_snapshot_totals(snapshot(cantidad=4))
