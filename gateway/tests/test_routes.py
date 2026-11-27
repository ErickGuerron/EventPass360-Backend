"""Controles estáticos de la tabla de rutas públicas."""

from src.config import UPSTREAM_NAMES
from src.routes import PUBLIC_ROUTES


def test_no_internal_route_is_published():
    assert all(not route.rule.startswith("/internal") for route in PUBLIC_ROUTES)


def test_invoice_emission_is_not_published():
    assert not any(
        route.rule == "/api/factura" and "POST" in route.methods for route in PUBLIC_ROUTES
    )


def test_every_route_points_to_a_known_upstream():
    assert all(route.upstream in UPSTREAM_NAMES for route in PUBLIC_ROUTES)


def test_method_and_rule_pairs_are_unique():
    pairs = [(method, route.rule) for route in PUBLIC_ROUTES for method in route.methods]

    assert len(pairs) == len(set(pairs))
