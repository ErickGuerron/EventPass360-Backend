# Guía de desarrollo: backend

Complementa `AGENTS.md`, que es obligatorio. Antes de programar, revise `docs/components.md`.

## Añadir una funcionalidad (slice)

1. Identifique el requisito (RF/RN), el servicio propietario de las tablas, los permisos y el criterio de aceptación en `EventPass360_Requisitos_v2.1.md`.
2. Defina el contrato REST. Añada la ruta en `gateway/src/routes.py` solo si es pública.
3. Cree la slice dentro del servicio propietario, por ejemplo `src/features/categories/create_category/`, con `route.py` (HTTP y DTO), `schema.py`, `handler.py` (caso de uso sin Flask) y un puerto o adaptador de persistencia si aporta valor.
4. Registre el blueprint en `src/bootstrap.py`. Las rutas no contienen SQL ni reglas comerciales.
5. Si cambia el esquema, cree una revisión de Alembic en `01_BaseDatos/migrations/versions/` y actualice `esquema.sql`. Nunca edite una revisión ya aplicada.
6. Escriba pruebas unitarias del handler con un fake del puerto (sin Flask ni base de datos) y pruebas HTTP de autorización y errores.
7. Ejecute `ruff check .`, `ruff format --check .` y `pytest` en el servicio. Actualice `docs/components.md` si añadió API compartida.

## Reglas de dependencias

- `shared_backend` no importa servicios de dominio ni contiene reglas de compra, catálogos o promociones.
- Ningún servicio importa código de otro servicio ni lee tablas ajenas. La comunicación es solo HTTP REST.
- El gateway no contiene lógica de negocio ni acceso a base de datos.

## Pendiente de la guía

La slice de referencia (categorías en Eventos) aún no existe. Cuando se implemente y se pruebe, esta guía debe apuntar a ella como plantilla canónica.
