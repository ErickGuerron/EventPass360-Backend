"""Repositorio de compras contra PostgreSQL real. Requiere TEST_DATABASE_URL con el esquema migrado.

Usa IDs fijos de semilla y solicitudes nuevas en cada ejecución. La base debe ser desechable.
"""

import os
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from src.features.confirmar.model import ESTADO_CONFIRMADA, ESTADO_PENDIENTE, Purchase, PurchaseLine
from src.features.confirmar.ports import DuplicateRequestError
from src.infrastructure.persistence.purchase_repository import SqlAlchemyPurchaseRepository

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
USER_ID = 9001
TICKET_ID = 9001

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="TEST_DATABASE_URL no configurada: no hay PostgreSQL de pruebas disponible",
    ),
]


@pytest.fixture(scope="module")
def engine():
    engine = create_engine(TEST_DATABASE_URL, future=True)
    seed = [
        "INSERT INTO eventpass.roles (id, nombre) VALUES (9001, 'CLIENTE') ON CONFLICT DO NOTHING",
        "INSERT INTO eventpass.usuarios (id, rol_id, nombre, correo, password_hash) VALUES "
        "(9001, 9001, 'Compra Test', 'compra-test@example.com', 'x') ON CONFLICT DO NOTHING",
        "INSERT INTO eventpass.categorias (id, nombre) VALUES (9001, 'Pruebas') "
        "ON CONFLICT DO NOTHING",
        "INSERT INTO eventpass.eventos (id, categoria_id, nombre, lugar, fecha) "
        "VALUES (9001, 9001, 'Evento de prueba', 'Lugar', now()) ON CONFLICT DO NOTHING",
        "INSERT INTO eventpass.tipos_entrada (id, evento_id, tipo, precio, stock) "
        "VALUES (9001, 9001, 'General', 25.00, 10) ON CONFLICT DO NOTHING",
    ]
    with engine.begin() as connection:
        for statement in seed:
            connection.execute(text(statement))
    yield engine
    engine.dispose()


def _purchase(solicitud_id: uuid.UUID) -> Purchase:
    line = PurchaseLine(
        tipo_entrada_id=TICKET_ID,
        evento_nombre="Evento de prueba",
        tipo_nombre="General",
        cantidad=2,
        precio_unitario=Decimal("25.00"),
        importe=Decimal("50.00"),
    )
    return Purchase(
        usuario_id=USER_ID,
        solicitud_id=solicitud_id,
        hash_solicitud="a" * 64,
        estado=ESTADO_PENDIENTE,
        subtotal=Decimal("50.00"),
        descuento=Decimal("0.00"),
        base_imponible=Decimal("50.00"),
        iva=Decimal("7.50"),
        total=Decimal("57.50"),
        lineas=(line,),
    )


def test_create_pending_persists_header_and_lines_and_can_be_found_again(engine):
    repository = SqlAlchemyPurchaseRepository(engine)
    solicitud = uuid.uuid4()

    created = repository.create_pending(_purchase(solicitud))
    found = repository.find_by_request(USER_ID, solicitud)

    assert created.id is not None and created.fecha is not None
    assert found is not None and found.id == created.id
    assert found.estado == ESTADO_PENDIENTE
    assert found.total == Decimal("57.50")
    assert found.lineas[0].cantidad == 2
    assert found.lineas[0].importe == Decimal("50.00")


def test_same_usuario_and_solicitud_is_rejected_as_duplicate(engine):
    repository = SqlAlchemyPurchaseRepository(engine)
    solicitud = uuid.uuid4()
    repository.create_pending(_purchase(solicitud))

    with pytest.raises(DuplicateRequestError):
        repository.create_pending(_purchase(solicitud))


def test_set_state_persists_estado_and_motivo(engine):
    repository = SqlAlchemyPurchaseRepository(engine)
    created = repository.create_pending(_purchase(uuid.uuid4()))

    repository.set_state(created.id, ESTADO_CONFIRMADA)
    stored = repository.get(created.id)

    assert stored.estado == ESTADO_CONFIRMADA
    assert stored.motivo_error is None


def test_list_for_user_returns_only_that_users_purchases(engine):
    repository = SqlAlchemyPurchaseRepository(engine)
    created = repository.create_pending(_purchase(uuid.uuid4()))

    listed = repository.list_for_user(USER_ID)

    assert any(item.id == created.id for item in listed)
    assert all(item.usuario_id == USER_ID for item in listed)
