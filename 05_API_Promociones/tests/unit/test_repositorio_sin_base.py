"""Sin DATABASE_URL el repositorio falla de forma cerrada (503) y nunca simula datos."""

import pytest
from eventpass_common.errors import DependencyUnavailableError
from eventpass_common.pagination import PageRequest
from src.domain.promocion import Promocion
from src.infrastructure.persistence.promociones_repository import PromocionesRepositorioSql
from tests.fabricas import construir_app


def test_repositorio_sin_motor_rechaza_cada_operacion_con_503():
    repositorio = PromocionesRepositorioSql(None)
    promocion = Promocion(id=None, cantidad_min=1, cantidad_max=2, porcentaje=0, estado="ACTIVO")

    with pytest.raises(DependencyUnavailableError):
        repositorio.listar(PageRequest(page=1, page_size=20))
    with pytest.raises(DependencyUnavailableError):
        repositorio.listar_activas()
    with pytest.raises(DependencyUnavailableError):
        repositorio.insertar(promocion)


def test_api_sin_base_responde_503_en_el_calculo_interno(claves_jwt):
    from tests.constantes import INTERNAL_TOKEN

    cliente = construir_app(claves_jwt).test_client()

    respuesta = cliente.post(
        "/internal/promociones/calcular",
        json={"cantidad_total": 2},
        headers={"X-Service-Token": INTERNAL_TOKEN},
    )

    assert respuesta.status_code == 503
    assert respuesta.get_json()["code"] == "DEPENDENCY_UNAVAILABLE"
