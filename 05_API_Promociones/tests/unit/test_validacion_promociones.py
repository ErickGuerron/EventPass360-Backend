"""Validación de DTO de Promociones: tipos estrictos, porcentajes como cadena y 400."""

from decimal import Decimal

import pytest
from eventpass_common.errors import BadRequestError
from src.contracts.promocion_json import parse_campos_promocion, promocion_a_json
from src.domain.promocion import Promocion
from src.features.calcular_promocion.schema import parse_cantidad_total


def test_creacion_aplica_estado_activo_y_maximo_nulo_por_defecto():
    campos = parse_campos_promocion({"cantidad_min": 3, "porcentaje": "5"}, parcial=False)

    assert campos == {
        "cantidad_min": 3,
        "cantidad_max": None,
        "porcentaje": Decimal("5"),
        "estado": "ACTIVO",
    }


@pytest.mark.parametrize("cantidad_min", [0, -1, 1.5, "2", True, None])
def test_cantidad_min_debe_ser_entero_mayor_o_igual_a_uno(cantidad_min):
    with pytest.raises(BadRequestError):
        parse_campos_promocion({"cantidad_min": cantidad_min, "porcentaje": "5"}, parcial=False)


@pytest.mark.parametrize("cantidad_max", [1.0, "4", True])
def test_cantidad_max_no_admite_tipos_distintos_de_entero_o_nulo(cantidad_max):
    with pytest.raises(BadRequestError):
        parse_campos_promocion(
            {"cantidad_min": 1, "cantidad_max": cantidad_max, "porcentaje": "5"}, parcial=False
        )


@pytest.mark.parametrize("porcentaje", [10.5, "10.555", "101", "-1", "abc", "", "NaN", "Infinity"])
def test_porcentaje_rechaza_flotantes_mas_de_dos_decimales_y_valores_no_finitos(porcentaje):
    with pytest.raises(BadRequestError):
        parse_campos_promocion({"cantidad_min": 1, "porcentaje": porcentaje}, parcial=False)


@pytest.mark.parametrize(
    ("porcentaje", "esperado"),
    [
        (10, Decimal("10")),
        ("10.5", Decimal("10.5")),
        ("0", Decimal("0")),
        ("100.00", Decimal("100")),
    ],
)
def test_porcentaje_acepta_cadena_o_entero_dentro_de_rango(porcentaje, esperado):
    campos = parse_campos_promocion({"cantidad_min": 1, "porcentaje": porcentaje}, parcial=False)

    assert campos["porcentaje"] == esperado


@pytest.mark.parametrize("estado", ["BORRADO", "activo", 1])
def test_estado_solo_admite_activo_o_inactivo(estado):
    with pytest.raises(BadRequestError):
        parse_campos_promocion(
            {"cantidad_min": 1, "porcentaje": "5", "estado": estado}, parcial=False
        )


@pytest.mark.parametrize(
    "body", [None, [], "texto", {"cantidad_min": 1, "porcentaje": "5", "id": 9}]
)
def test_cuerpo_no_objeto_o_con_campos_desconocidos_es_400(body):
    with pytest.raises(BadRequestError):
        parse_campos_promocion(body, parcial=False)


def test_parcial_devuelve_solo_los_campos_presentes():
    assert parse_campos_promocion({"porcentaje": "7"}, parcial=True) == {"porcentaje": Decimal("7")}
    assert parse_campos_promocion({}, parcial=True) == {}


def test_maximo_nulo_explicito_significa_sin_limite_en_actualizacion():
    assert parse_campos_promocion({"cantidad_max": None}, parcial=True) == {"cantidad_max": None}


def test_promocion_se_serializa_con_porcentaje_de_dos_decimales_como_cadena():
    promocion = Promocion(
        id=7, cantidad_min=5, cantidad_max=None, porcentaje=Decimal("10.5"), estado="ACTIVO"
    )

    assert promocion_a_json(promocion) == {
        "id": 7,
        "cantidad_min": 5,
        "cantidad_max": None,
        "porcentaje": "10.50",
        "estado": "ACTIVO",
    }


@pytest.mark.parametrize("cantidad_total", [0, -3, 1.0, "2", True, None])
def test_cantidad_total_debe_ser_entero_positivo(cantidad_total):
    with pytest.raises(BadRequestError):
        parse_cantidad_total({"cantidad_total": cantidad_total})


def test_cantidad_total_acepta_entero_positivo():
    assert parse_cantidad_total({"cantidad_total": 11}) == 11


@pytest.mark.parametrize("body", [None, [], {}])
def test_calculo_sin_cuerpo_valido_es_400(body):
    with pytest.raises(BadRequestError):
        parse_cantidad_total(body)
