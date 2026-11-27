from eventpass_common.config import load_service_settings
from eventpass_common.errors import ConflictError
from eventpass_common.flask_app import create_flask_app


def build_app():
    settings = load_service_settings("pruebas", 5999, env={})
    app = create_flask_app(settings)

    @app.get("/conflicto")
    def conflict():
        raise ConflictError("Stock insuficiente", code="INSUFFICIENT_STOCK")

    @app.get("/explota")
    def explode():
        raise RuntimeError("secreto: DSN postgresql://usuario:clave@host")

    return app


def test_domain_error_keeps_stable_code_and_status():
    response = build_app().test_client().get("/conflicto")

    assert response.status_code == 409
    assert response.get_json()["code"] == "INSUFFICIENT_STOCK"


def test_unexpected_error_hides_internal_details():
    response = build_app().test_client().get("/explota")

    body = response.get_json()
    assert response.status_code == 500
    assert body["code"] == "INTERNAL_ERROR"
    assert "secreto" not in response.get_data(as_text=True)
    assert "clave" not in response.get_data(as_text=True)
