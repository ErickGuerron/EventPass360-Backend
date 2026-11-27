# EventPass360: backend

Servicios Flask del sistema EventPass 360 (Fase 1, arquitectura SOA). Este repositorio contiene las cinco APIs, el API Gateway, el paquete técnico compartido y la configuración de migraciones.

La especificación está en [`EventPass360_Requisitos_v2.1.md`](EventPass360_Requisitos_v2.1.md). Las reglas de trabajo están en [`AGENTS.md`](AGENTS.md). El repositorio de la aplicación Flutter es independiente.

## Servicios

| Carpeta | Servicio | Puerto |
|---|---|---:|
| `02_API_Compras/` | Compras | 5000 |
| `03_API_Usuarios/` | Usuarios | 5001 |
| `04_API_Eventos/` | Eventos | 5002 |
| `05_API_Promociones/` | Promociones | 5003 |
| `06_API_Facturacion/` | Facturación | 5004 |
| `gateway/` | API Gateway | 8080 |
| `shared_backend/` | Paquete técnico `eventpass360-common` (sin reglas de negocio) | — |
| `01_BaseDatos/` | Alembic (historial único de migraciones) | — |

## Estado

Incluido: configuración, errores, verificación JWT, cliente HTTP entre servicios, paginación, logging, health `live`/`ready`, tabla de rutas públicas del gateway y baseline de Alembic.

Pendiente, en este orden: esquema inicial y semillas; slice de referencia de categorías; Usuarios (login y RBAC); Eventos y stock; Promociones y cotización; Compras (saga con idempotencia); Facturación (XML y PDF); orquestador `manage.py`; rate limit y CORS del gateway.

## Requisitos

- Python 3.10 o superior.
- PostgreSQL de Supabase accesible por TLS. Ninguna credencial se versiona: copie cada `.env.example` a un archivo local ignorado por Git.

## Instalación y pruebas

Desde la carpeta de cada servicio:

```bash
cd 02_API_Compras
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

`requirements.txt` instala `shared_backend` en modo editable y usa `constraints.txt` para fijar versiones.

Ejecución de un servicio, con las variables de su `.env.example` exportadas:

```bash
python app.py
curl http://127.0.0.1:5000/health/live
```

Calidad, desde la raíz del repositorio:

```bash
ruff check .
ruff format --check .
```

## Migraciones

Solo se ejecutan de forma explícita, nunca al arrancar un servicio. Defina `MIGRATION_DATABASE_URL` con el usuario de migración y ejecute desde la raíz:

```bash
python -m alembic -c 01_BaseDatos/alembic.ini heads
python -m alembic -c 01_BaseDatos/alembic.ini upgrade head
python -m alembic -c 01_BaseDatos/alembic.ini check
```

La revision inicial es `0001_initial_schema` (tablas de la seccion 7). `esquema.sql` es su snapshot offline; `datos.sql` queda pendiente. Las pruebas del esquema no requieren base de datos: `python -m pytest -q 01_BaseDatos/tests`.

## Decisiones clave

- Los servicios se comunican solo por HTTP REST y no importan código de negocio de otro servicio.
- Montos con `Decimal` y redondeo `ROUND_HALF_UP`. El backend calcula precios, descuentos, IVA y total.
- El gateway no contiene lógica de negocio y no confía en URLs enviadas por el cliente.
- Cada proceso tiene su propio pool de conexiones y sus propios secretos.

Documentación: [`docs/components.md`](docs/components.md) y [`docs/development.md`](docs/development.md).
