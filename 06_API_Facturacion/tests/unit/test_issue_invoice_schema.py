"""Validación del cuerpo de POST /internal/factura: importes como cadenas, enteros estrictos."""

from decimal import Decimal

import pytest
from eventpass_common.errors import BadRequestError
from src.features.issue_invoice.schema import parse_issue_invoice_request
from tests.factories import snapshot_payload


def test_valid_payload_becomes_snapshot_with_decimal_amounts():
    snap = parse_issue_invoice_request(snapshot_payload())

    assert snap.compra_id == 1001
    assert snap.usuario_id == 7
    assert snap.lineas[0].cantidad == 3
    assert snap.lineas[0].precio_unitario == Decimal("25.00")
    assert snap.total == Decimal("81.94")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.pop("total"),
        lambda p: p.update(total=81.94),
        lambda p: p.update(compra_id=True),
        lambda p: p.update(compra_id="1001"),
        lambda p: p.update(extra="campo-no-permitido"),
        lambda p: p["evento_lineas"][0].update(cantidad=0),
        lambda p: p["evento_lineas"][0].update(cantidad=2.5),
        lambda p: p["evento_lineas"][0].update(cantidad=True),
        lambda p: p["evento_lineas"][0].update(precio_unitario=25.0),
        lambda p: p.update(evento_lineas=[]),
        lambda p: p["cliente"].update(correo="sin-arroba"),
        lambda p: p.update(descuento="-1.00"),
    ],
)
def test_malformed_payload_is_bad_request(mutate):
    payload = snapshot_payload()
    mutate(payload)

    with pytest.raises(BadRequestError):
        parse_issue_invoice_request(payload)


@pytest.mark.parametrize("body", [None, [], "texto"])
def test_non_object_body_is_bad_request(body):
    with pytest.raises(BadRequestError):
        parse_issue_invoice_request(body)
