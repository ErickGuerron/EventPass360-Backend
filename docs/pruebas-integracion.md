# Pruebas de integración con PostgreSQL (Docker)

Las pruebas de integración se ejecutan contra un PostgreSQL efímero en Docker. **Nunca apuntan a
Supabase**: la base de prueba escucha solo en `127.0.0.1:5433` y se llama `eventpass_test`.

## Requisitos

- Docker Desktop abierto y con el motor activo (`docker info` responde).
- Python 3.10+ con las dependencias del backend instaladas (ver "Instalación").
- Puerto 5433 libre. Para cambiarlo: `$env:TEST_DB_PORT = "5544"` antes de los comandos.

## Roles de prueba

Cada módulo se prueba con **su propio rol de servicio** (`TEST_DATABASE_URL`), así que los
permisos de `grants.sql` quedan verificados. Solo las fixtures de siembra y limpieza usan el rol
propietario (`TEST_ADMIN_DATABASE_URL`, el migrador), porque necesitan escribir en tablas ajenas.
Si `TEST_ADMIN_DATABASE_URL` no está definida, las fixtures usan la URL de servicio.

## Flujo completo (PowerShell, desde `backend/`)

```powershell
# 1. Crear o arrancar el contenedor y esperar a que Postgres responda.
python 01_BaseDatos\scripts\test_db.py up

# 2. Preparar la base: verifica lo existente y crea solo lo que falta.
#    Orden: bootstrap.sql (roles y esquema) -> alembic upgrade head -> grants.sql -> semillas.
python 01_BaseDatos\scripts\test_db.py prepare

# 3. Ejecutar cada módulo con su rol. "env" define TEST_DATABASE_URL y TEST_ADMIN_DATABASE_URL.
foreach ($par in @(@("usuarios", "03_API_Usuarios"), @("eventos", "04_API_Eventos"),
                   @("promociones", "05_API_Promociones"), @("facturacion", "06_API_Facturacion"))) {
    (python 01_BaseDatos\scripts\test_db.py env $par[0]) | ForEach-Object { Invoke-Expression $_ }
    Push-Location $par[1]
    python -m pytest -q tests/integration
    Pop-Location
}

# 4. Prueba end-to-end de la cotización con Compras, Eventos y Promociones reales.
(python 01_BaseDatos\scripts\test_db.py env promociones) | ForEach-Object { Invoke-Expression $_ }
python scripts\e2e_cotizacion.py

# 5. Al terminar, eliminar el contenedor y las credenciales locales (se pierden los datos).
python 01_BaseDatos\scripts\test_db.py down
```

`prepare` es seguro de repetir: cada paso verifica primero lo que ya existe. Las claves de los
roles se renuevan en cada `prepare` y se guardan en `01_BaseDatos/.env.test`, ignorado por git.

## Qué hace cada comando

| Comando | Efecto |
|---|---|
| `up` | Crea el contenedor `eventpass-test-pg` (`postgres:16-alpine`) o lo arranca si existe. Genera la clave del superusuario local. |
| `prepare` | Muestra el estado previo. Ejecuta `bootstrap.sql`, renueva claves de roles, migra con Alembic (rol migrador), verifica tablas, aplica `grants.sql` y asegura los roles de prueba `ADMIN` y `CLIENTE`. |
| `env <servicio>` | Imprime `TEST_DATABASE_URL` (rol del servicio) y `TEST_ADMIN_DATABASE_URL` (rol migrador) para PowerShell. Servicios: `usuarios`, `eventos`, `promociones`, `compras`, `facturacion`, `migrator`. |
| `down` | Elimina el contenedor y `01_BaseDatos/.env.test`. |

## Resultados verificados

Con `prepare`, cada módulo con su rol de servicio, sobre PostgreSQL 16 en Docker:

| Módulo | Pruebas de integración |
|---|---|
| 03 Usuarios | 4 passed |
| 04 Eventos | 11 passed (incluye concurrencia de stock) |
| 05 Promociones | 15 passed (incluye CP-17: solape y concurrencia) |
| 06 Facturación | 5 passed |

Prueba end-to-end (`scripts/e2e_cotizacion.py`): levanta Eventos (5002), Promociones (5003) y
Compras (5000) como procesos reales, cada uno con su rol. **17 de 17 comprobaciones** pasan:
CP-04 completo (75.00 / 3.75 / 71.25 / 10.69 / 81.94), promoción sin máximo, 401, 403, 400,
409 por stock y 404.

Observación: con Promociones detenido, Compras responde **504 `DEPENDENCY_TIMEOUT`**, no 503.
En este Windows, un puerto cerrado en loopback agota el tiempo de espera en lugar de rechazar la
conexión. La especificación pide 503 para conexión rechazada; queda documentado como diferencia
del entorno.

Pruebas sin base de datos (siempre aplican), desde `backend/` o cada módulo:

```powershell
python -m pytest -q 01_BaseDatos/tests
python -m pytest -q -m "not integration"   # dentro de cada módulo
```

## Instalación del entorno

Desde `backend/`, con un venv activo. La instalación se hace desde cada carpeta de módulo porque
sus `requirements*.txt` usan rutas relativas:

```powershell
python -m pip install -c constraints.txt -e shared_backend -r 01_BaseDatos\requirements.txt pytest ruff
cd 03_API_Usuarios
python -m pip install -c ..\constraints.txt -e ..\shared_backend -r requirements-dev.txt
cd ..
```

Repite el `pip install` de cada módulo que vayas a probar.

## Migración de la base compartida (Supabase)

Estas pruebas nunca tocan Supabase. Dos cambios que sí deben aplicarse allí, con autorización y
respaldo previo:
- `0002_fix_promociones_exclusion`: corrige el desbordamiento de promociones sin máximo.
- `grants.sql`: añade `DELETE` sobre `tipos_entrada` a `eventpass_eventos`, protegido por la FK
  `detalle_compra` → `tipos_entrada` (`ON DELETE RESTRICT`).
