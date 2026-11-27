"""Contrato HTTP de Facturación: autenticación, autorización y cabeceras."""

import pytest
from src.bootstrap import create_app
from tests.factories import (
    AUDIENCE,
    INTERNAL_TOKEN,
    ISSUER,
    generate_key_pair,
    issue_token,
    snapshot_payload,
)
from tests.fakes import FakeInvoiceRepository

INTERNAL_HEADERS = {"X-Service-Token": INTERNAL_TOKEN}


@pytest.fixture(scope="module")
def keys():
    return generate_key_pair()


@pytest.fixture
def repository():
    return FakeInvoiceRepository()


def _env(public_pem, *, with_internal_token=True):
    env = {"JWT_PUBLIC_KEY": public_pem, "JWT_ISSUER": ISSUER, "JWT_AUDIENCE": AUDIENCE}
    if with_internal_token:
        env["INTERNAL_SERVICE_TOKEN"] = INTERNAL_TOKEN
    return env


@pytest.fixture
def client(keys, repository):
    _, public_pem = keys
    return create_app(env=_env(public_pem), repository=repository).test_client()


def _emit(client, compra_id=1001, usuario_id=7):
    return client.post(
        "/internal/factura",
        json=snapshot_payload(compra_id=compra_id, usuario_id=usuario_id),
        headers=INTERNAL_HEADERS,
    )


def _bearer(keys, user_id, role="CLIENTE"):
    private_pem, _ = keys
    return {"Authorization": f"Bearer {issue_token(private_pem, user_id, role)}"}


def test_internal_emission_requires_service_token(client):
    response = client.post("/internal/factura", json=snapshot_payload())
    wrong = client.post(
        "/internal/factura",
        json=snapshot_payload(),
        headers={"X-Service-Token": "incorrecto"},
    )

    assert response.status_code == 401
    assert response.get_json()["code"] == "UNAUTHORIZED"
    assert wrong.status_code == 401


def test_internal_emission_is_closed_when_service_token_not_configured(keys):
    _, public_pem = keys
    app = create_app(
        env=_env(public_pem, with_internal_token=False),
        repository=FakeInvoiceRepository(),
    )

    response = app.test_client().post(
        "/internal/factura", json=snapshot_payload(), headers=INTERNAL_HEADERS
    )

    assert response.status_code == 401


def test_emission_creates_then_retry_returns_same_invoice(client):
    created = _emit(client)
    retried = _emit(client)

    assert created.status_code == 201
    assert retried.status_code == 200
    assert created.get_json()["numero"] == "FAC-000000001"
    assert retried.get_json()["factura_id"] == created.get_json()["factura_id"]
    assert retried.get_json()["numero"] == "FAC-000000001"


def test_emission_with_inconsistent_totals_is_bad_request_without_effects(client, repository):
    payload = snapshot_payload()
    payload["total"] = "81.95"

    response = client.post("/internal/factura", json=payload, headers=INTERNAL_HEADERS)

    assert response.status_code == 400
    assert response.get_json()["code"] == "BAD_REQUEST"
    assert repository.issue_calls == 0


def test_public_routes_require_a_valid_bearer_token(client):
    assert client.get("/api/factura").status_code == 401
    assert client.get("/api/factura/1/pdf").status_code == 401
    garbage = client.get("/api/factura", headers={"Authorization": "Bearer no-es-jwt"})
    assert garbage.status_code == 401


def test_client_list_is_scoped_to_own_invoices(client, keys):
    _emit(client, compra_id=1, usuario_id=7)
    _emit(client, compra_id=2, usuario_id=8)

    own = client.get("/api/factura", headers=_bearer(keys, 7))
    everything = client.get("/api/factura", headers=_bearer(keys, 1, "ADMIN"))

    assert own.status_code == 200
    assert [item["usuario_id"] for item in own.get_json()["items"]] == [7]
    assert own.get_json()["total"] == 1
    assert everything.get_json()["total"] == 2
    assert "xml" not in own.get_json()["items"][0]


def test_list_validates_page_size_and_compra_filter(client, keys):
    headers = _bearer(keys, 1, "ADMIN")

    assert client.get("/api/factura?page_size=500", headers=headers).status_code == 400
    assert client.get("/api/factura?compra_id=abc", headers=headers).status_code == 400


def test_owner_downloads_xml_with_mime_and_attachment_name(client, keys):
    invoice_id = _emit(client).get_json()["factura_id"]

    response = client.get(f"/api/factura/{invoice_id}/xml", headers=_bearer(keys, 7))

    assert response.status_code == 200
    assert response.mimetype == "application/xml"
    assert response.headers["Content-Disposition"] == 'attachment; filename="FAC-000000001.xml"'
    assert response.data.startswith(b"<?xml")


def test_pdf_download_uses_pdf_mime(client, keys):
    invoice_id = _emit(client).get_json()["factura_id"]

    response = client.get(f"/api/factura/{invoice_id}/pdf", headers=_bearer(keys, 7))

    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF-")


def test_other_client_gets_same_404_as_missing_invoice(client, keys):
    invoice_id = _emit(client, usuario_id=7).get_json()["factura_id"]

    other = client.get(f"/api/factura/{invoice_id}/xml", headers=_bearer(keys, 8))
    missing = client.get("/api/factura/999/xml", headers=_bearer(keys, 8))

    assert other.status_code == 404
    assert missing.status_code == 404
    assert other.get_json()["code"] == missing.get_json()["code"] == "NOT_FOUND"
    assert other.get_json()["message"] == missing.get_json()["message"]


def test_admin_downloads_invoice_of_any_client(client, keys):
    invoice_id = _emit(client, usuario_id=7).get_json()["factura_id"]

    response = client.get(f"/api/factura/{invoice_id}/pdf", headers=_bearer(keys, 1, "ADMIN"))

    assert response.status_code == 200


def test_without_database_protected_operations_fail_closed(keys):
    _, public_pem = keys
    app = create_app(env=_env(public_pem))

    response = app.test_client().get("/api/factura", headers=_bearer(keys, 7))

    assert response.status_code == 503
    assert response.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"
