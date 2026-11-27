# Servicio Eventos (puerto 5002)

Catálogos (categorías, eventos, tipos de entrada) y stock interno. Todos los endpoints exigen JWT
ES256 verificado con `JWT_PUBLIC_KEY`, `JWT_ISSUER` y `JWT_AUDIENCE`; si falta alguno, la API
responde 401 (cierre seguro).

## Autorización

- Lectura: cualquier principal válido (CLIENTE o ADMIN).
- Escritura de catálogo (POST, PATCH, DELETE): solo `rol = ADMIN`; si no, 403.
- `/internal/stock/*`: no usa JWT. Cabecera `X-Service-Token` comparada en tiempo constante con
  `INTERNAL_SERVICE_TOKEN`. **Mecanismo provisional**, decisión pendiente; no es el diseño final.
  No se publica en el gateway.

## Endpoints

| Método | Ruta | Notas |
|---|---|---|
| GET | `/api/categorias` | Paginado (`page`, `page_size` ≤ 100). |
| GET/PATCH | `/api/categorias/<id>` | PATCH: `nombre`, `estado`. |
| POST | `/api/categorias` | Nombre único (409). Estado inicial ACTIVO. |
| DELETE | `/api/categorias/<id>` | Baja lógica: `INACTIVO`, 204. |
| GET | `/api/eventos` | Filtros `categoria_id` y `q` (búsqueda por nombre, sin distinguir mayúsculas). |
| GET/PATCH | `/api/eventos/<id>` | |
| POST | `/api/eventos` | `categoria_id` debe existir y estar ACTIVO, si no 400. |
| DELETE | `/api/eventos/<id>` | Baja lógica: `INACTIVO`, 204. |
| GET | `/api/tipos-entrada` | Filtro opcional `evento_id`. Paginado. |
| GET/PATCH | `/api/tipos-entrada/<id>` | PATCH: `tipo`, `precio`, `stock`. `evento_id` no se cambia. |
| POST | `/api/tipos-entrada` | `evento_id` debe existir y estar ACTIVO (400 si no). `(evento_id, tipo)` único (409). |
| DELETE | `/api/tipos-entrada/<id>` | Borrado físico. Si una compra lo referencia, la FK RESTRICT da 409. |
| GET | `/api/eventos/<id>/entradas` | Tipos de entrada del evento con precio y stock. 404 si el evento no existe. |
| POST | `/internal/stock/descontar` | Ver sección Stock. |
| POST | `/internal/stock/reponer` | Ver sección Stock. |

## Dinero y validación

- Precio: cadena decimal con hasta 2 decimales (`"25.00"`), no negativo. Los floats se rechazan.
- Cantidades y stock: enteros JSON. Rechazados: 0 o negativos (cantidad), fraccionarios, cadenas y booleanos.
- Fechas: ISO 8601 con zona horaria obligatoria (se acepta sufijo `Z`).
- Errores: `{code, message, request_id}`.

## Stock interno

Body: `{"compra_id": int>0, "items": [{"tipo_entrada_id": int>0, "cantidad": int>0}]}`.

- Las líneas con el mismo `tipo_entrada_id` se suman antes de validar (RN-07).
- Descuento: una transacción. Bloqueo de filas en orden de id. Si cualquier línea no alcanza, se
  revierte el lote completo y responde 409 `INSUFFICIENT_STOCK`. Un id inexistente da 404.
- Idempotencia durable en `stock_operaciones` (única por `compra_id` + `tipo_operacion`):
  - Mismo `compra_id` y mismo payload canónico: 200 con el resultado guardado, sin tocar stock.
  - Mismo `compra_id` con payload distinto: 409 `CONFLICT`.
- Reposición (`reponer`): exige un DESCUENTO previo para la compra cuyo payload coincida
  exactamente; si no existe, 409. Se aplica una sola vez (el reintento devuelve el resultado guardado).
- Respuesta de éxito: 200 para descuento y reposición.

## Pruebas

```bash
cd 04_API_Eventos
python -m pytest -q
```

Las pruebas de `tests/integration` requieren `TEST_DATABASE_URL` apuntando a una base de pruebas
desechable con el esquema de `01_BaseDatos` aplicado (`alembic upgrade head`). Sin la variable se
omiten con motivo explícito. Las pruebas unitarias no requieren base de datos ni red.

## Pendiente conocido

- El rol `eventpass_eventos` no tiene `DELETE` sobre `tipos_entrada` en `01_BaseDatos/grants.sql`
  (RN-09). El borrado físico fallará con permiso denegado hasta corregir ese grant.
- Los endpoints de lectura no filtran por estado: un CLIENTE puede ver registros INACTIVO.
  Decisión pendiente.
