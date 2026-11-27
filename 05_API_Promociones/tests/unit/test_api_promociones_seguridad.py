"""Autorización: JWT de ADMIN para CRUD y X-Service-Token para cálculo interno (cierre seguro)."""

import pytest
from tests.constantes import INTERNAL_TOKEN
from tests.fabricas import construir_app

CALCULO = "/internal/promociones/calcular"
CUERPO_VALIDO = {"cantidad_total": 3}


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("get", "/api/promociones"),
        ("get", "/api/promociones/1"),
        ("post", "/api/promociones"),
        ("patch", "/api/promociones/1"),
        ("put", "/api/promociones/1"),
        ("delete", "/api/promociones/1"),
    ],
)
def test_crud_sin_token_responde_401(cliente, metodo, ruta):
    respuesta = getattr(cliente, metodo)(ruta, json={"porcentaje": "5"})

    assert respuesta.status_code == 401
    assert respuesta.get_json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize("cabecera", ["Basic abc", "Bearer", "Bearer   "])
def test_cabecera_de_autorizacion_malformada_responde_401(cliente, cabecera):
    respuesta = cliente.get("/api/promociones", headers={"Authorization": cabecera})

    assert respuesta.status_code == 401


def test_token_vencido_responde_401(cliente, emitir_token):
    token = emitir_token(expira_en=-30)

    respuesta = cliente.get("/api/promociones", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 401


def test_token_con_audiencia_ajena_responde_401(cliente, emitir_token):
    token = emitir_token(aud="otra-audiencia")

    respuesta = cliente.get("/api/promociones", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 401


def test_rol_distinto_de_admin_responde_403(cliente, emitir_token):
    token = emitir_token(rol="CLIENTE")

    respuesta = cliente.get("/api/promociones", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 403
    assert respuesta.get_json()["code"] == "FORBIDDEN"


def test_calculo_sin_service_token_responde_401_aunque_el_cuerpo_sea_valido(cliente):
    respuesta = cliente.post(CALCULO, json=CUERPO_VALIDO)

    assert respuesta.status_code == 401
    assert respuesta.get_json()["code"] == "UNAUTHORIZED"


def test_calculo_no_acepta_un_jwt_de_usuario_como_token_de_servicio(cliente, cabecera_admin):
    token_usuario = cabecera_admin["Authorization"].removeprefix("Bearer ")

    respuesta = cliente.post(
        CALCULO, json=CUERPO_VALIDO, headers={"X-Service-Token": token_usuario}
    )

    assert respuesta.status_code == 401


def test_calculo_con_service_token_incorrecto_responde_401(cliente):
    respuesta = cliente.post(
        CALCULO, json=CUERPO_VALIDO, headers={"X-Service-Token": "token-equivocado"}
    )

    assert respuesta.status_code == 401


def test_calculo_sin_token_interno_configurado_queda_cerrado(claves_jwt, repositorio):
    cliente = construir_app(claves_jwt, repositorio, con_token_interno=False).test_client()

    respuesta = cliente.post(CALCULO, json=CUERPO_VALIDO, headers={"X-Service-Token": ""})

    assert respuesta.status_code == 401


def test_calculo_con_service_token_correcto_responde_200(cliente):
    respuesta = cliente.post(
        CALCULO, json=CUERPO_VALIDO, headers={"X-Service-Token": INTERNAL_TOKEN}
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {"porcentaje": "0.00", "promocion_id": None}
