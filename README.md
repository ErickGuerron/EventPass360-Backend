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
| `gateway/` | API Gateway | 3000 |
| `shared_backend/` | Paquete técnico `eventpass360-common` (sin reglas de negocio) | — |
| `01_BaseDatos/` | Alembic (historial único de migraciones) | — |

## Estado

Incluido: configuración, errores, verificación JWT, cliente HTTP entre servicios, paginación, logging, health `live`/`ready`, tabla de rutas públicas del gateway y baseline de Alembic.

Orquestador `manage.py` incluido (ver [Levantar el proyecto](#levantar-el-proyecto-con-el-orquestador)).

Pendiente, en este orden: semillas; Usuarios (login y RBAC); Eventos y stock; Promociones y cotización; Compras (saga con idempotencia); Facturación (XML y PDF); rate limit y CORS del gateway.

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

## Levantar el proyecto con el orquestador

`manage.py` arranca el gateway y las cinco APIs (Eventos, Promociones, Usuarios, Facturación y Compras; el gateway es el último) con un solo comando. Los procesos se lanzan con el mismo intérprete de Python que ejecuta `manage.py`, así que ese entorno debe tener las dependencias de todos los servicios. El detalle del diseño está en [`orchestrator/README.md`](orchestrator/README.md).

### 1. Preparar el entorno (una vez)

Desde `backend/`, crear y activar un entorno virtual:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux: source .venv/bin/activate
```

Instalar las dependencias de cada servicio **desde su propia carpeta**: sus `requirements.txt` usan `-e ../shared_backend`, que se resuelve respecto a la carpeta actual.

```bash
cd 02_API_Compras
python -m pip install -r requirements.txt
cd ..

cd 03_API_Usuarios
python -m pip install -r requirements.txt
cd ..

cd 04_API_Eventos
python -m pip install -r requirements.txt
cd ..

cd 05_API_Promociones
python -m pip install -r requirements.txt
cd ..

cd 06_API_Facturacion
python -m pip install -r requirements.txt
cd ..

cd gateway
python -m pip install -r requirements.txt
cd ..
```

### 2. Configurar el `.env` raíz

El orquestador lee **un único** archivo `backend/.env` (ignorado por Git) y entrega a cada proceso solo sus variables. Los servicios no leen `.env` por sí mismos. Copie la plantilla de la sección «Plantilla sin valores reales» de [`orchestrator/README.md`](orchestrator/README.md) y sustituya cada marcador `<...>` con valores reales.

Como mínimo debe tener:

- `USUARIOS_DATABASE_URL`, `EVENTOS_DATABASE_URL`, `PROMOCIONES_DATABASE_URL` y `FACTURACION_DATABASE_URL`: DSN `postgresql+psycopg://` de cada rol, por TLS.
- `JWT_PRIVATE_KEY` (solo la recibe Usuarios), `JWT_PUBLIC_KEY`, `JWT_ISSUER` y `JWT_AUDIENCE`.
- `INTERNAL_SERVICE_TOKEN`, de al menos 16 caracteres.

Si falta una variable requerida, `up` se detiene con un mensaje del tipo `falta X en el .env raíz`. Los mensajes nunca muestran valores.

**Las migraciones no las ejecuta el orquestador.** Antes del primer `up`, aplique el esquema con la sección [Migraciones](#migraciones). `up --migrate` está fuera de alcance.

### 3. Revisar y arrancar

Con el entorno activado, desde `backend/`:

```bash
python manage.py status      # supervisor y estado de cada servicio
python manage.py up          # arranca los servicios en orden y espera readiness
python manage.py health      # /health/live y /health/ready de cada uno
```

`up` arranca en este orden: `eventos`, `promociones`, `usuarios`, `facturacion`, `compras` y `gateway`. Un servicio queda `listo` cuando su readiness responde 200. Si el puerto ya está ocupado por un proceso que no gestiona el orquestador, ese servicio queda en `error` y el proceso ajeno no se toca.

Con todo arriba, el gateway atiende en `http://127.0.0.1:3000` y reenvía las rutas públicas, por ejemplo `POST /api/login`.

### 4. Operar

```bash
python manage.py stop eventos          # detiene solo ese servicio
python manage.py start eventos         # lo vuelve a arrancar
python manage.py restart compras
python manage.py logs facturacion --lines 100
python manage.py down                  # detiene servicios gestionados y el supervisor
```

Un servicio detenido con `stop` o `down` no vuelve a arrancar solo. Los estados y logs viven en `backend/.orchestrator/` (ignorado por Git).

### Problemas comunes

- **`falta X en el .env raíz`**: revise `backend/.env` contra la plantilla.
- **Cambié un puerto en `gateway/.env` y no se aplica**: `up` lee solo `backend/.env`. Los `.env` de cada servicio se ignoran. `up` muestra un aviso si `backend/.env` no existe.
- **`facturacion` termina con código 1 (`No module named 'reportlab'`)**: instale `06_API_Facturacion/requirements.txt` en el mismo intérprete que ejecuta `manage.py`.
- **`supervisor ya en ejecución`**: ya hay un supervisor activo; use `status`, o `down` antes de volver a levantar.
- **Servicio en `error`**: revise `python manage.py logs <servicio>`. Si el puerto está ocupado, libérelo a mano; el orquestador no mata procesos ajenos.
- **Frontend Flutter Web bloqueado por CORS**: el gateway aún no envía encabezados CORS. Android, Windows y el emulador no lo necesitan.

## Migraciones

Solo se ejecutan de forma explícita, nunca al arrancar un servicio. Defina `MIGRATION_DATABASE_URL` con el usuario de migración y ejecute desde la raíz:

```bash
python -m alembic -c 01_BaseDatos/alembic.ini heads
python -m alembic -c 01_BaseDatos/alembic.ini upgrade head
python -m alembic -c 01_BaseDatos/alembic.ini check
```

La revision inicial es `0001_initial_schema` (tablas de la seccion 7). `esquema.sql` es su snapshot offline; `datos.sql` queda pendiente. Las pruebas del esquema no requieren base de datos: `python -m pytest -q 01_BaseDatos/tests`.

## Datos de prueba (seed)

Antes de ejecutarlo, la base debe tener el esquema aplicado (`upgrade head`). El seed inserta:
roles ADMIN y CLIENTE, dos usuarios ficticios, cinco categorías con `theme_key`, ocho eventos
activos con coordenadas, dos tipos de entrada por evento y los cuatro tramos de promoción de
RN-02 (1–2 = 0 %, 3–4 = 5 %, 5–9 = 10 %, 10 o más = 15 %).

```powershell
$env:SEED_DATABASE_URL = "<DSN postgresql+psycopg:// de un rol con DML en esas tablas, con sslmode=require>"
python 01_BaseDatos/scripts/seed_datos.py
Remove-Item Env:\SEED_DATABASE_URL
```

- Las contraseñas se generan al ejecutar y se imprimen una sola vez. Solo se guarda su hash.
  Para elegirlas, define `SEED_ADMIN_PASSWORD` y `SEED_CLIENT_PASSWORD` (mínimo 12 caracteres).
- Es reejecutable: no duplica filas ni cambia contraseñas de usuarios existentes. Una promoción
  que se solape con una activa se omite y se informa.
- La categoría «Teatro» no tiene eventos, para probar el estado vacío.
- Las pruebas de los datos no necesitan base: `python -m pytest -q 01_BaseDatos/tests`.

## Decisiones clave

- Los servicios se comunican solo por HTTP REST y no importan código de negocio de otro servicio.
- Montos con `Decimal` y redondeo `ROUND_HALF_UP`. El backend calcula precios, descuentos, IVA y total.
- El gateway no contiene lógica de negocio y no confía en URLs enviadas por el cliente.
- Cada proceso tiene su propio pool de conexiones y sus propios secretos.

Documentación: [`docs/components.md`](docs/components.md) y [`docs/development.md`](docs/development.md).
