"""Stock interno (Compras): descuento transaccional, idempotencia durable y reposición única."""

from __future__ import annotations

from tests.unit.fakes import FakeWorld
from tests.unit.support import build_client

DESCUENTO = "/internal/stock/descontar"
REPOSICION = "/internal/stock/reponer"


def _headers(service_env):
    return {"X-Service-Token": service_env["INTERNAL_SERVICE_TOKEN"]}


def _post(client, path, service_env, compra_id, items):
    return client.post(
        path,
        json={"compra_id": compra_id, "items": items},
        headers=_headers(service_env),
    )


def _world(stock: dict[int, int]) -> FakeWorld:
    world = FakeWorld()
    world.stock_store.stock.update(stock)
    return world


def test_descuento_decrements_each_ticket_type_and_returns_result(service_env):
    world = _world({1: 10, 2: 5})
    client = build_client(service_env, world)

    response = _post(
        client,
        DESCUENTO,
        service_env,
        7,
        [{"tipo_entrada_id": 1, "cantidad": 3}, {"tipo_entrada_id": 2, "cantidad": 1}],
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "compra_id": 7,
        "tipo_operacion": "DESCUENTO",
        "items": [
            {"tipo_entrada_id": 1, "cantidad": 3, "stock": 7},
            {"tipo_entrada_id": 2, "cantidad": 1, "stock": 4},
        ],
    }
    assert world.stock_store.stock == {1: 7, 2: 4}


def test_repeated_lines_are_grouped_before_checking_stock(service_env):
    world = _world({1: 4})
    client = build_client(service_env, world)

    response = _post(
        client,
        DESCUENTO,
        service_env,
        8,
        [{"tipo_entrada_id": 1, "cantidad": 2}, {"tipo_entrada_id": 1, "cantidad": 3}],
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "INSUFFICIENT_STOCK"
    assert world.stock_store.stock == {1: 4}
    assert world.stock_store.operations == {}


def test_insufficient_stock_on_one_item_reverts_the_whole_batch(service_env):
    world = _world({1: 10, 2: 1})
    client = build_client(service_env, world)

    response = _post(
        client,
        DESCUENTO,
        service_env,
        9,
        [{"tipo_entrada_id": 1, "cantidad": 5}, {"tipo_entrada_id": 2, "cantidad": 2}],
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "INSUFFICIENT_STOCK"
    assert world.stock_store.stock == {1: 10, 2: 1}
    assert world.stock_store.operations == {}


def test_retry_with_same_payload_returns_stored_result_without_touching_stock(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    items = [{"tipo_entrada_id": 1, "cantidad": 4}]

    first = _post(client, DESCUENTO, service_env, 11, items)
    second = _post(client, DESCUENTO, service_env, 11, items)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.get_json() == first.get_json()
    assert world.stock_store.stock == {1: 6}
    assert len(world.stock_store.operations) == 1


def test_same_compra_with_different_payload_is_409_and_changes_nothing(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    _post(client, DESCUENTO, service_env, 12, [{"tipo_entrada_id": 1, "cantidad": 4}])

    response = _post(client, DESCUENTO, service_env, 12, [{"tipo_entrada_id": 1, "cantidad": 1}])

    assert response.status_code == 409
    assert response.get_json()["code"] == "CONFLICT"
    assert world.stock_store.stock == {1: 6}


def test_invalid_lines_are_400_and_have_no_effects(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    invalid_bodies = [
        {"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": 0}]},
        {"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": -2}]},
        {"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": 1.5}]},
        {"compra_id": 1, "items": [{"tipo_entrada_id": 1, "cantidad": "2"}]},
        {"compra_id": "1", "items": [{"tipo_entrada_id": 1, "cantidad": 1}]},
        {"compra_id": 1, "items": []},
        {"compra_id": 1},
    ]

    statuses = [
        client.post(DESCUENTO, json=body, headers=_headers(service_env)).status_code
        for body in invalid_bodies
    ]

    assert statuses == [400] * len(invalid_bodies)
    assert world.stock_store.stock == {1: 10}
    assert world.stock_store.operations == {}


def test_unknown_ticket_type_is_404_and_reverts_the_batch(service_env):
    world = _world({1: 5})
    client = build_client(service_env, world)

    response = _post(
        client,
        DESCUENTO,
        service_env,
        13,
        [{"tipo_entrada_id": 1, "cantidad": 1}, {"tipo_entrada_id": 99, "cantidad": 1}],
    )

    assert response.status_code == 404
    assert world.stock_store.stock == {1: 5}
    assert world.stock_store.operations == {}


def test_reposicion_without_previous_descuento_is_409(service_env):
    world = _world({1: 5})
    client = build_client(service_env, world)

    response = _post(client, REPOSICION, service_env, 14, [{"tipo_entrada_id": 1, "cantidad": 1}])

    assert response.status_code == 409
    assert world.stock_store.stock == {1: 5}
    assert world.stock_store.operations == {}


def test_reposicion_restores_stock_once_and_retry_does_not_add_again(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    items = [{"tipo_entrada_id": 1, "cantidad": 3}]
    _post(client, DESCUENTO, service_env, 15, items)

    first = _post(client, REPOSICION, service_env, 15, items)
    retry = _post(client, REPOSICION, service_env, 15, items)

    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.get_json() == first.get_json()
    assert world.stock_store.stock == {1: 10}


def test_reposicion_must_match_the_descuento_it_compensates(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    _post(client, DESCUENTO, service_env, 16, [{"tipo_entrada_id": 1, "cantidad": 3}])

    response = _post(client, REPOSICION, service_env, 16, [{"tipo_entrada_id": 1, "cantidad": 5}])

    assert response.status_code == 409
    assert world.stock_store.stock == {1: 7}


def test_reposicion_with_different_payload_after_success_is_409(service_env):
    world = _world({1: 10})
    client = build_client(service_env, world)
    items = [{"tipo_entrada_id": 1, "cantidad": 3}]
    _post(client, DESCUENTO, service_env, 17, items)
    _post(client, REPOSICION, service_env, 17, items)

    response = _post(client, REPOSICION, service_env, 17, [{"tipo_entrada_id": 1, "cantidad": 1}])

    assert response.status_code == 409
    assert world.stock_store.stock == {1: 10}
