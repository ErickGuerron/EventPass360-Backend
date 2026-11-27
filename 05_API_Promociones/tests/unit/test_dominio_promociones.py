"""Dominio puro de promociones: tramos RN-02, RN-14, redondeo RN-05 y rangos sin solape RN-08."""

from decimal import Decimal

import pytest
from eventpass_common.errors import BadRequestError
from src.domain.promocion import (
    Promocion,
    buscar_solape,
    formatear_porcentaje,
    resolver_descuento,
    validar_rango,
)

TRAMOS_RN02 = [
    Promocion(id=1, cantidad_min=1, cantidad_max=2, porcentaje=Decimal("0"), estado="ACTIVO"),
    Promocion(id=2, cantidad_min=3, cantidad_max=4, porcentaje=Decimal("5"), estado="ACTIVO"),
    Promocion(id=3, cantidad_min=5, cantidad_max=9, porcentaje=Decimal("10"), estado="ACTIVO"),
    Promocion(id=4, cantidad_min=10, cantidad_max=None, porcentaje=Decimal("15"), estado="ACTIVO"),
]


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
def test_tramos_rn02_aplican_porcentaje_segun_cantidad_total(cantidad_total, porcentaje_esperado):
    descuento = resolver_descuento(cantidad_total, TRAMOS_RN02)

    assert formatear_porcentaje(descuento.porcentaje) == porcentaje_esperado


def test_la_promocion_aplicada_se_identifica_por_su_id():
    assert resolver_descuento(7, TRAMOS_RN02).promocion_id == 3


def test_sin_promocion_activa_aplicable_el_descuento_es_cero():
    descuento = resolver_descuento(3, [])

    assert formatear_porcentaje(descuento.porcentaje) == "0.00"
    assert descuento.promocion_id is None


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (Decimal("5"), "5.00"),
        (Decimal("0"), "0.00"),
        (Decimal("100"), "100.00"),
        (Decimal("12.345"), "12.35"),
        (Decimal("12.344"), "12.34"),
    ],
)
def test_formatear_porcentaje_usa_dos_decimales_con_redondeo_mitad_hacia_arriba(valor, esperado):
    assert formatear_porcentaje(valor) == esperado


def test_buscar_solape_detecta_rangos_que_comparten_un_valor():
    candidata = Promocion(
        id=None, cantidad_min=2, cantidad_max=3, porcentaje=Decimal("5"), estado="ACTIVO"
    )

    assert buscar_solape(candidata, TRAMOS_RN02) is TRAMOS_RN02[0]


def test_rangos_contiguos_no_se_solapan():
    candidata = Promocion(
        id=None, cantidad_min=3, cantidad_max=4, porcentaje=Decimal("5"), estado="ACTIVO"
    )
    existentes = [TRAMOS_RN02[0], TRAMOS_RN02[2], TRAMOS_RN02[3]]

    assert buscar_solape(candidata, existentes) is None


def test_rango_sin_maximo_solapa_todo_valor_mayor_o_igual_a_su_minimo():
    candidata = Promocion(
        id=None, cantidad_min=12, cantidad_max=None, porcentaje=Decimal("20"), estado="ACTIVO"
    )

    assert buscar_solape(candidata, [TRAMOS_RN02[3]]) is TRAMOS_RN02[3]


def test_promocion_inactiva_no_bloquea_un_rango():
    inactiva = Promocion(
        id=9, cantidad_min=1, cantidad_max=None, porcentaje=Decimal("1"), estado="INACTIVO"
    )
    candidata = Promocion(
        id=None, cantidad_min=3, cantidad_max=4, porcentaje=Decimal("5"), estado="ACTIVO"
    )

    assert buscar_solape(candidata, [inactiva]) is None


def test_una_promocion_no_se_solapa_consigo_misma_al_actualizarse():
    actual = Promocion(
        id=2, cantidad_min=3, cantidad_max=4, porcentaje=Decimal("5"), estado="ACTIVO"
    )

    assert buscar_solape(actual, [actual]) is None


@pytest.mark.parametrize(
    ("cantidad_min", "cantidad_max", "porcentaje"),
    [
        (0, None, Decimal("5")),
        (-1, None, Decimal("5")),
        (5, 4, Decimal("5")),
        (1, 2, Decimal("-0.01")),
        (1, 2, Decimal("100.01")),
    ],
)
def test_validar_rango_rechaza_valores_fuera_de_regla(cantidad_min, cantidad_max, porcentaje):
    with pytest.raises(BadRequestError):
        validar_rango(cantidad_min, cantidad_max, porcentaje)


@pytest.mark.parametrize(
    ("cantidad_min", "cantidad_max", "porcentaje"),
    [(1, None, Decimal("0")), (1, 1, Decimal("100")), (4, 9, Decimal("12.50"))],
)
def test_validar_rango_acepta_limites_validos(cantidad_min, cantidad_max, porcentaje):
    validar_rango(cantidad_min, cantidad_max, porcentaje)
