"""Tabla explícita de rutas públicas. Todo lo no listado responde 404; /internal nunca aparece."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PublicRoute:
    methods: tuple[str, ...]
    rule: str
    upstream: str


PUBLIC_ROUTES: tuple[PublicRoute, ...] = (
    # Usuarios
    PublicRoute(("POST",), "/api/login", "usuarios"),
    PublicRoute(("POST",), "/api/registro", "usuarios"),
    PublicRoute(("GET", "POST"), "/api/usuarios", "usuarios"),
    PublicRoute(("GET",), "/api/usuarios/estadisticas", "usuarios"),
    PublicRoute(("GET", "PATCH", "PUT", "DELETE"), "/api/usuarios/<int:usuario_id>", "usuarios"),
    PublicRoute(("GET", "POST"), "/api/roles", "usuarios"),
    PublicRoute(("GET", "PATCH", "PUT", "DELETE"), "/api/roles/<int:rol_id>", "usuarios"),
    PublicRoute(("GET", "PATCH"), "/api/perfil", "usuarios"),
    # Eventos
    PublicRoute(("GET", "POST"), "/api/categorias", "eventos"),
    PublicRoute(("GET", "PATCH", "PUT", "DELETE"), "/api/categorias/<int:categoria_id>", "eventos"),
    PublicRoute(("GET", "POST"), "/api/eventos", "eventos"),
    PublicRoute(("GET",), "/api/eventos/estadisticas", "eventos"),
    PublicRoute(("GET", "PATCH", "PUT", "DELETE"), "/api/eventos/<int:evento_id>", "eventos"),
    PublicRoute(("GET",), "/api/eventos/<int:evento_id>/entradas", "eventos"),
    PublicRoute(("GET", "POST"), "/api/tipos-entrada", "eventos"),
    PublicRoute(("GET", "PATCH", "PUT", "DELETE"), "/api/tipos-entrada/<int:tipo_id>", "eventos"),
    # Promociones
    PublicRoute(("GET", "POST"), "/api/promociones", "promociones"),
    PublicRoute(
        ("GET", "PATCH", "PUT", "DELETE"), "/api/promociones/<int:promocion_id>", "promociones"
    ),
    # Compras (la emisión de factura y el cálculo interno no se publican)
    PublicRoute(("POST",), "/api/compras/cotizar", "compras"),
    PublicRoute(("GET", "POST"), "/api/compras", "compras"),
    PublicRoute(("GET",), "/api/compras/estadisticas", "compras"),
    PublicRoute(("GET",), "/api/compras/<int:compra_id>", "compras"),
    PublicRoute(("POST",), "/api/compras/<int:compra_id>/anular", "compras"),
    # Facturación (solo lectura de documentos)
    PublicRoute(("GET",), "/api/factura", "facturacion"),
    PublicRoute(("GET",), "/api/factura/<int:factura_id>/xml", "facturacion"),
    PublicRoute(("GET",), "/api/factura/<int:factura_id>/pdf", "facturacion"),
)
