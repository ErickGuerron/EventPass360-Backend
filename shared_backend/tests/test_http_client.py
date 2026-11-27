import httpx
import pytest
from eventpass_common.errors import (
    DependencyTimeoutError,
    DependencyUnavailableError,
    UpstreamInvalidError,
)
from eventpass_common.http_client import HttpTransport


def transport_with(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return HttpTransport(
        "http://servicio.test/", default_headers={"X-Service-Token": "t"}, client=client
    )


def test_success_returns_parsed_payload_and_propagates_request_id():
    seen = {}

    def handler(request):
        seen["request_id"] = request.headers["X-Request-ID"]
        seen["service_token"] = request.headers["X-Service-Token"]
        return httpx.Response(201, json={"id": 1})

    response = transport_with(handler).request_json(
        "POST", "/api/x", request_id="r-1", json_body={}
    )

    assert response.status_code == 201
    assert response.payload == {"id": 1}
    assert seen == {"request_id": "r-1", "service_token": "t"}


def test_unsafe_operation_is_never_retried():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ConnectError("caído", request=request)

    with pytest.raises(DependencyUnavailableError):
        transport_with(handler).request_json("POST", "/internal/stock/descontar")

    assert len(calls) == 1


def test_safe_operation_retries_exactly_once_on_timeout():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("lento", request=request)

    with pytest.raises(DependencyTimeoutError):
        transport_with(handler).request_json("GET", "/api/x", retry_safe=True)

    assert len(calls) == 2


def test_service_unavailable_status_maps_to_503_error():
    with pytest.raises(DependencyUnavailableError):
        transport_with(lambda r: httpx.Response(503)).request_json("GET", "/api/x")


def test_internal_server_error_from_upstream_is_invalid_response():
    with pytest.raises(UpstreamInvalidError):
        transport_with(lambda r: httpx.Response(500)).request_json("GET", "/api/x")


def test_non_json_body_is_invalid_response():
    with pytest.raises(UpstreamInvalidError):
        transport_with(lambda r: httpx.Response(200, content=b"<html>")).request_json(
            "GET", "/api/x"
        )


def test_client_error_is_returned_to_caller_for_domain_mapping():
    response = transport_with(
        lambda r: httpx.Response(409, json={"code": "CONFLICT"})
    ).request_json("POST", "/api/x")

    assert response.status_code == 409
    assert response.payload == {"code": "CONFLICT"}
