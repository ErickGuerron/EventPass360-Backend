"""Validación de la entrada de cotización: solo cantidades enteras positivas y forma del cuerpo."""

import pytest
from eventpass_common.errors import BadRequestError
from src.features.cotizacion.domain import RequestedItem
from src.features.cotizacion.schema import parse_quote_request


def test_valid_body_is_parsed_into_requested_items():
    body = {"items": [{"tipo_entrada_id": 1, "cantidad": 3}, {"tipo_entrada_id": 2, "cantidad": 1}]}

    assert parse_quote_request(body) == [
        RequestedItem(tipo_entrada_id=1, cantidad=3),
        RequestedItem(tipo_entrada_id=2, cantidad=1),
    ]


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        "items",
        {},
        {"items": []},
        {"items": "no-lista"},
        {"items": [None]},
        {"items": [{"tipo_entrada_id": 1}]},
        {"items": [{"cantidad": 1}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": 0}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": -2}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": 2.5}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": 3.0}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": "3"}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": True}]},
        {"items": [{"tipo_entrada_id": 0, "cantidad": 1}]},
        {"items": [{"tipo_entrada_id": "1", "cantidad": 1}]},
        {"items": [{"tipo_entrada_id": 1, "cantidad": 1}, {"tipo_entrada_id": 2, "cantidad": 0}]},
    ],
)
def test_invalid_body_is_rejected_as_bad_request(body):
    with pytest.raises(BadRequestError):
        parse_quote_request(body)
