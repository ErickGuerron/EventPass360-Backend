# Servicio Promociones (puerto 5003)

Gestiona los tramos de descuento por cantidad total del carrito (RF-07, RN-01 a RN-08, RN-14).

## Contrato HTTP

Todas las rutas de administración exigen `Authorization: Bearer <JWT ES256>` con rol `ADMIN`.
Sin token válido: 401. Rol distinto de ADMIN: 403. Los errores usan `{code, message, request_id}`.

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/api/promociones?page=&page_size=` | 200 `{items, page, page_size, total, has_next}` |
| GET | `/api/promociones/<id>` | 200 promoción, 404 si no existe |
| POST | `/api/promociones` | 201 promoción; 400 datos inválidos; 409 solape activo |
| PATCH / PUT | `/api/promociones/<id>` | 200 promoción; campos omitidos conservan su valor |
| DELETE | `/api/promociones/<id>` | 204 baja lógica (`estado` = `INACTIVO`) |
| POST | `/internal/promociones/calcular` | 200 `{porcentaje, promocion_id}` |

Promoción: `{id, cantidad_min, cantidad_max, porcentaje, estado}`. `cantidad_max` nulo significa
sin límite. `porcentaje` se transporta como cadena con dos decimales (`"10.00"`). Entrada: entero
o cadena decimal con máximo dos decimales y rango 0–100; los flotantes se rechazan.
`estado` es `ACTIVO` (por defecto) o `INACTIVO`.

### Cálculo interno

- Cabecera obligatoria `X-Service-Token`, comparada en tiempo constante con `INTERNAL_SERVICE_TOKEN`.
  Sin token configurado, o si no coincide, responde 401. Un JWT de usuario no sirve como token de servicio.
- Cuerpo `{"cantidad_total": <entero >= 1>}`. Otro valor responde 400.
- Devuelve el porcentaje de la promoción ACTIVA que contiene la cantidad. Sin promoción aplicable:
  `{"porcentaje": "0.00", "promocion_id": null}` (RN-14).

**Decisión pendiente (provisional):** la especificación §8 nombra `POST /api/promociones/calcular`.
Este servicio expone el cálculo solo en `/internal/promociones/calcular` hasta que se decida la ruta
definitiva y el mecanismo de autenticación entre servicios.

## Reglas

- Rangos activos sin solape (RN-08). La aplicación lo comprueba antes de escribir y la restricción
  `EXCLUDE` de la BD (`ex_promociones_rangos_activos_sin_solape`) es la red de seguridad: su violación
  (SQLSTATE 23P01) responde 409.
- Los tramos iniciales de RN-02 no están codificados: viven como datos (`datos.sql`, pendiente).
- Cada cambio en la tabla se aplica en el siguiente cálculo, sin reiniciar el servicio (RN-03).

## Configuración

Copiar `.env.example` a un archivo local no versionado. Variables propias: `PROMOCIONES_PORT`,
`PROMOCIONES_HOST`, `DATABASE_URL`, `JWT_PUBLIC_KEY`, `JWT_ISSUER`, `JWT_AUDIENCE`,
`INTERNAL_SERVICE_TOKEN`. Sin `DATABASE_URL` el servicio arranca, `/health/ready` responde 503 y las
operaciones de datos responden 503 (fallo cerrado).

## Pruebas

```bash
python -m pytest -q                 # unitarias; integración se salta sin TEST_DATABASE_URL
TEST_DATABASE_URL=postgresql+psycopg://... python -m pytest -q tests/integration
```

`TEST_DATABASE_URL` debe apuntar a una base de **pruebas** con el esquema de Alembic preparado. Las
pruebas vacían `eventpass.promociones` antes y después de cada caso: nunca usar la base compartida.
