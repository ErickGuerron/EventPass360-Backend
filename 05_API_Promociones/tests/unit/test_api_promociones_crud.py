"""CRUD de promociones por HTTP con repositorio en memoria: códigos, cuerpos y efectos."""

from decimal import Decimal

from src.domain.promocion import Promocion
from tests.constantes import INTERNAL_TOKEN

RUTA = "/api/promociones"


def test_crear_devuelve_201_con_porcentaje_como_cadena_de_dos_decimales(cliente, cabecera_admin):
    respuesta = cliente.post(
        RUTA, json={"cantidad_min": 3, "cantidad_max": 4, "porcentaje": "5"}, headers=cabecera_admin
    )

    assert respuesta.status_code == 201
    assert respuesta.get_json() == {
        "id": 1,
        "cantidad_min": 3,
        "cantidad_max": 4,
        "porcentaje": "5.00",
        "estado": "ACTIVO",
    }


def test_crear_con_rango_activo_solapado_responde_409_y_no_persiste(
    cliente, cabecera_admin, repositorio
):
    cliente.post(
        RUTA, json={"cantidad_min": 1, "cantidad_max": 4, "porcentaje": "0"}, headers=cabecera_admin
    )

    respuesta = cliente.post(
        RUTA,
        json={"cantidad_min": 4, "cantidad_max": 9, "porcentaje": "10"},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 409
    assert respuesta.get_json()["code"] == "CONFLICT"
    assert len(repositorio.filas) == 1


def test_crear_inactiva_sobre_rango_ocupado_se_permite(cliente, cabecera_admin):
    cliente.post(RUTA, json={"cantidad_min": 1, "porcentaje": "0"}, headers=cabecera_admin)

    respuesta = cliente.post(
        RUTA,
        json={"cantidad_min": 2, "cantidad_max": 3, "porcentaje": "5", "estado": "INACTIVO"},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 201


def test_crear_con_maximo_menor_que_minimo_responde_400_sin_persistir(
    cliente, cabecera_admin, repositorio
):
    respuesta = cliente.post(
        RUTA,
        json={"cantidad_min": 5, "cantidad_max": 4, "porcentaje": "5"},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 400
    assert respuesta.get_json()["code"] == "BAD_REQUEST"
    assert repositorio.escrituras == 0


def test_cuerpo_json_invalido_responde_400(cliente, cabecera_admin):
    respuesta = cliente.post(
        RUTA, data="no-es-json", content_type="application/json", headers=cabecera_admin
    )

    assert respuesta.status_code == 400


def test_obtener_promocion_inexistente_responde_404(cliente, cabecera_admin):
    respuesta = cliente.get(f"{RUTA}/999", headers=cabecera_admin)

    assert respuesta.status_code == 404
    assert respuesta.get_json()["code"] == "NOT_FOUND"


def test_listado_es_paginado_y_ordenado_por_id(cliente, cabecera_admin, repositorio):
    for minimo in (1, 3, 5):
        repositorio.insertar(
            Promocion(
                id=None,
                cantidad_min=minimo,
                cantidad_max=minimo,
                porcentaje=Decimal("1"),
                estado="ACTIVO",
            )
        )

    respuesta = cliente.get(f"{RUTA}?page=2&page_size=2", headers=cabecera_admin)

    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert [item["id"] for item in cuerpo["items"]] == [3]
    assert cuerpo["total"] == 3
    assert cuerpo["has_next"] is False


def test_listado_con_page_size_fuera_de_rango_responde_400(cliente, cabecera_admin):
    respuesta = cliente.get(f"{RUTA}?page_size=500", headers=cabecera_admin)

    assert respuesta.status_code == 400


def test_patch_cambia_solo_el_campo_enviado(cliente, cabecera_admin):
    cliente.post(
        RUTA, json={"cantidad_min": 1, "cantidad_max": 2, "porcentaje": "0"}, headers=cabecera_admin
    )

    respuesta = cliente.patch(f"{RUTA}/1", json={"porcentaje": "12.5"}, headers=cabecera_admin)

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {
        "id": 1,
        "cantidad_min": 1,
        "cantidad_max": 2,
        "porcentaje": "12.50",
        "estado": "ACTIVO",
    }


def test_activar_promocion_solapada_responde_409(cliente, cabecera_admin):
    cliente.post(
        RUTA, json={"cantidad_min": 1, "cantidad_max": 4, "porcentaje": "0"}, headers=cabecera_admin
    )
    cliente.post(
        RUTA,
        json={"cantidad_min": 5, "cantidad_max": 9, "porcentaje": "10", "estado": "INACTIVO"},
        headers=cabecera_admin,
    )

    respuesta = cliente.put(
        f"{RUTA}/2", json={"cantidad_min": 4, "estado": "ACTIVO"}, headers=cabecera_admin
    )

    assert respuesta.status_code == 409


def test_actualizar_promocion_inexistente_responde_404(cliente, cabecera_admin):
    respuesta = cliente.patch(f"{RUTA}/42", json={"porcentaje": "1"}, headers=cabecera_admin)

    assert respuesta.status_code == 404


def test_delete_es_baja_logica_con_204_y_conserva_el_registro(cliente, cabecera_admin):
    cliente.post(RUTA, json={"cantidad_min": 1, "porcentaje": "0"}, headers=cabecera_admin)

    respuesta = cliente.delete(f"{RUTA}/1", headers=cabecera_admin)
    consulta = cliente.get(f"{RUTA}/1", headers=cabecera_admin)

    assert respuesta.status_code == 204
    assert respuesta.data == b""
    assert consulta.get_json()["estado"] == "INACTIVO"


def test_delete_promocion_inexistente_responde_404(cliente, cabecera_admin):
    respuesta = cliente.delete(f"{RUTA}/77", headers=cabecera_admin)

    assert respuesta.status_code == 404


def test_calculo_interno_usa_la_promocion_activa_del_repositorio(
    cliente, cabecera_admin, repositorio
):
    for minimo, maximo, porcentaje in ((1, 2, "0"), (3, 4, "5"), (5, 9, "10"), (10, None, "15")):
        cliente.post(
            RUTA,
            json={"cantidad_min": minimo, "cantidad_max": maximo, "porcentaje": porcentaje},
            headers=cabecera_admin,
        )

    respuesta = cliente.post(
        "/internal/promociones/calcular",
        json={"cantidad_total": 7},
        headers={"X-Service-Token": INTERNAL_TOKEN},
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {"porcentaje": "10.00", "promocion_id": 3}
