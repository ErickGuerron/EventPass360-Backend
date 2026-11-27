"""Integración con PostgreSQL real: CRUD, restricción EXCLUDE (CP-17), CP-05 y CP-06."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from src.domain.promocion import RangoSolapadoError
from src.features.crear_promocion.handler import crear_promocion
from src.infrastructure.persistence.promociones_repository import PromocionesRepositorioSql
from tests.constantes import INTERNAL_TOKEN
from tests.fabricas import construir_app
from tests.integration.conftest import SKIP_SIN_BASE, TEST_DATABASE_URL, sembrar_tramos_rn02

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(TEST_DATABASE_URL is None, reason=SKIP_SIN_BASE),
]

PROMOCIONES = "/api/promociones"
CALCULO = "/internal/promociones/calcular"


@pytest.fixture
def cliente_bd(claves_jwt, base_limpia):
    return construir_app(claves_jwt, database_url=TEST_DATABASE_URL).test_client()


@pytest.fixture
def cabecera_interna() -> dict[str, str]:
    return {"X-Service-Token": INTERNAL_TOKEN}


def _filas(engine) -> list[tuple]:
    with engine.connect() as conn:
        return [
            tuple(fila)
            for fila in conn.execute(
                text(
                    "SELECT cantidad_min, cantidad_max, porcentaje::text, estado "
                    "FROM eventpass.promociones ORDER BY id"
                )
            )
        ]


def test_crud_completo_persiste_y_responde_con_contrato(cliente_bd, cabecera_admin, base_limpia):
    creada = cliente_bd.post(
        PROMOCIONES,
        json={"cantidad_min": 3, "cantidad_max": 4, "porcentaje": "5"},
        headers=cabecera_admin,
    )
    id_creada = creada.get_json()["id"]

    consulta = cliente_bd.get(f"{PROMOCIONES}/{id_creada}", headers=cabecera_admin)
    cambiada = cliente_bd.patch(
        f"{PROMOCIONES}/{id_creada}", json={"porcentaje": "7.5"}, headers=cabecera_admin
    )
    baja = cliente_bd.delete(f"{PROMOCIONES}/{id_creada}", headers=cabecera_admin)
    tras_baja = cliente_bd.get(f"{PROMOCIONES}/{id_creada}", headers=cabecera_admin)

    assert creada.status_code == 201
    assert creada.get_json()["porcentaje"] == "5.00"
    assert consulta.status_code == 200
    assert cambiada.get_json()["porcentaje"] == "7.50"
    assert baja.status_code == 204
    assert tras_baja.get_json()["estado"] == "INACTIVO"
    assert _filas(base_limpia) == [(3, 4, "7.50", "INACTIVO")]


def test_solape_activo_se_rechaza_con_409_sin_persistir(cliente_bd, cabecera_admin, base_limpia):
    sembrar_tramos_rn02(base_limpia)

    respuesta = cliente_bd.post(
        PROMOCIONES,
        json={"cantidad_min": 4, "cantidad_max": 6, "porcentaje": "8"},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 409
    assert respuesta.get_json()["code"] == "CONFLICT"
    assert len(_filas(base_limpia)) == 4


def test_red_de_seguridad_de_la_bd_rechaza_un_solape_insertado_por_sql(base_limpia):
    with base_limpia.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO eventpass.promociones "
                "(cantidad_min, cantidad_max, porcentaje, estado) "
                "VALUES (1, 2, 0, 'ACTIVO')"
            )
        )

    with pytest.raises(IntegrityError) as error, base_limpia.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO eventpass.promociones "
                "(cantidad_min, cantidad_max, porcentaje, estado) "
                "VALUES (2, 3, 5, 'ACTIVO')"
            )
        )

    assert error.value.orig.sqlstate == "23P01"
    assert len(_filas(base_limpia)) == 1


def test_un_rango_inactivo_puede_solapar_sin_violar_la_restriccion(base_limpia):
    sembrar_tramos_rn02(base_limpia)

    with base_limpia.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO eventpass.promociones "
                "(cantidad_min, cantidad_max, porcentaje, estado) "
                "VALUES (2, 3, 5, 'INACTIVO')"
            )
        )

    assert len(_filas(base_limpia)) == 5


@pytest.mark.parametrize(
    ("cantidad_total", "porcentaje_esperado"),
    [
        (1, "0.00"),
        (2, "0.00"),
        (3, "5.00"),
        (4, "5.00"),
        (5, "10.00"),
        (9, "10.00"),
        (10, "15.00"),
        (11, "15.00"),
    ],
)
def test_cp05_limites_de_tramos_con_datos_rn02(
    cliente_bd, cabecera_interna, base_limpia, cantidad_total, porcentaje_esperado
):
    sembrar_tramos_rn02(base_limpia)

    respuesta = cliente_bd.post(
        CALCULO, json={"cantidad_total": cantidad_total}, headers=cabecera_interna
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json()["porcentaje"] == porcentaje_esperado


def test_sin_promocion_activa_el_calculo_devuelve_cero_y_sin_identificador(
    cliente_bd, cabecera_interna, base_limpia
):
    respuesta = cliente_bd.post(CALCULO, json={"cantidad_total": 5}, headers=cabecera_interna)

    assert respuesta.get_json() == {"porcentaje": "0.00", "promocion_id": None}


def test_cp06_cambio_de_promocion_activa_se_refleja_sin_reiniciar(
    cliente_bd, cabecera_admin, cabecera_interna, base_limpia
):
    ids = sembrar_tramos_rn02(base_limpia)
    tramo_3_4 = ids[1]

    antes = cliente_bd.post(CALCULO, json={"cantidad_total": 3}, headers=cabecera_interna)
    cliente_bd.patch(
        f"{PROMOCIONES}/{tramo_3_4}", json={"porcentaje": "7.5"}, headers=cabecera_admin
    )
    despues = cliente_bd.post(CALCULO, json={"cantidad_total": 3}, headers=cabecera_interna)
    cliente_bd.delete(f"{PROMOCIONES}/{tramo_3_4}", headers=cabecera_admin)
    tras_baja = cliente_bd.post(CALCULO, json={"cantidad_total": 3}, headers=cabecera_interna)

    assert antes.get_json()["porcentaje"] == "5.00"
    assert despues.get_json()["porcentaje"] == "7.50"
    assert tras_baja.get_json() == {"porcentaje": "0.00", "promocion_id": None}


def test_cp17_concurrencia_solo_una_de_dos_altas_solapadas_se_acepta(base_limpia):
    repositorio = PromocionesRepositorioSql(base_limpia)
    barrera = Barrier(2)

    def intentar(minimo: int, maximo: int) -> str:
        barrera.wait()
        try:
            crear_promocion(
                repositorio,
                {
                    "cantidad_min": minimo,
                    "cantidad_max": maximo,
                    "porcentaje": Decimal("5"),
                    "estado": "ACTIVO",
                },
            )
        except RangoSolapadoError:
            return "rechazada"
        return "aceptada"

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = sorted(pool.map(lambda args: intentar(*args), [(1, 5), (3, 8)]))

    assert resultados == ["aceptada", "rechazada"]
    assert len(_filas(base_limpia)) == 1
