"""Rutas de compras: roles, propiedad, validación y códigos HTTP, sin red ni base."""

from uuid import uuid4

import pytest
from src.bootstrap import create_app
from tests.support import FakeDiscounts, FakeTickets, make_settings, make_token, ticket
from tests.support_confirmar import (
    FakeCustomers,
    FakeEventDirectory,
    FakeInvoices,
    FakePurchaseRepository,
    FakeStock,
)


@pytest.fixture
def repo():
    return FakePurchaseRepository()


@pytest.fixture
def client(key_pair, repo):
    private_pem, public_pem = key_pair
    app = create_app(
        make_settings(public_pem),
        events=FakeTickets({1: ticket(1, "25.00", 10)}),
        promotions=FakeDiscounts(),
        purchases=repo,
        event_directory=FakeEventDirectory(),
        customers=FakeCustomers(),
        stock=FakeStock(),
        invoices=FakeInvoices(),
    )
    return app.test_client()


def _bearer(key_pair, rol="CLIENTE", sub="7") -> dict[str, str]:
    private_pem, _ = key_pair
    return {"Authorization": f"Bearer {make_token(private_pem, rol=rol, sub=sub)}"}


def _body(solicitud=None, items=None):
    return {
        "solicitud_id": str(solicitud or uuid4()),
        "items": items or [{"tipo_entrada_id": 1, "cantidad": 2}],
    }


def test_client_creates_a_confirmed_purchase_with_201(client, key_pair):
    response = client.post("/api/compras", json=_body(), headers=_bearer(key_pair))

    assert response.status_code == 201
    body = response.get_json()
    assert body["estado"] == "CONFIRMADA"
    assert body["factura_id"] is not None
    assert body["lineas"][0]["precio_unitario"] == "25.00"


def test_repeating_the_same_solicitud_answers_200(client, key_pair):
    body = _body()
    first = client.post("/api/compras", json=body, headers=_bearer(key_pair))
    second = client.post("/api/compras", json=body, headers=_bearer(key_pair))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.get_json()["compra_id"] == first.get_json()["compra_id"]


def test_admin_cannot_buy(client, key_pair):
    response = client.post("/api/compras", json=_body(), headers=_bearer(key_pair, rol="ADMIN"))

    assert response.status_code == 403


def test_missing_token_is_unauthorized(client):
    response = client.post("/api/compras", json=_body())

    assert response.status_code == 401


def test_client_price_fields_are_rejected(client, key_pair):
    body = _body()
    body["total"] = "0.01"

    response = client.post("/api/compras", json=body, headers=_bearer(key_pair))

    assert response.status_code == 400


@pytest.mark.parametrize("solicitud", ["no-es-uuid", 12, None])
def test_solicitud_must_be_a_uuid_string(client, key_pair, solicitud):
    body = _body()
    body["solicitud_id"] = solicitud

    response = client.post("/api/compras", json=body, headers=_bearer(key_pair))

    assert response.status_code == 400


def test_client_reads_only_own_purchases(client, key_pair):
    created = client.post("/api/compras", json=_body(), headers=_bearer(key_pair, sub="7"))
    purchase_id = created.get_json()["compra_id"]

    own = client.get(f"/api/compras/{purchase_id}", headers=_bearer(key_pair, sub="7"))
    other = client.get(f"/api/compras/{purchase_id}", headers=_bearer(key_pair, sub="8"))

    assert own.status_code == 200
    assert other.status_code == 404


def test_client_list_contains_only_own_purchases(client, key_pair):
    client.post("/api/compras", json=_body(), headers=_bearer(key_pair, sub="7"))
    client.post("/api/compras", json=_body(), headers=_bearer(key_pair, sub="8"))

    response = client.get("/api/compras", headers=_bearer(key_pair, sub="7"))

    assert response.status_code == 200
    assert len(response.get_json()["items"]) == 1


def test_admin_list_contains_every_purchase(client, key_pair):
    client.post("/api/compras", json=_body(), headers=_bearer(key_pair, sub="7"))
    client.post("/api/compras", json=_body(), headers=_bearer(key_pair, sub="8"))

    response = client.get("/api/compras", headers=_bearer(key_pair, rol="ADMIN", sub="1"))

    assert len(response.get_json()["items"]) == 2


def test_unknown_request_fields_are_rejected(client, key_pair):
    body = _body()
    body["usuario_id"] = 99

    response = client.post("/api/compras", json=body, headers=_bearer(key_pair))

    assert response.status_code == 400
