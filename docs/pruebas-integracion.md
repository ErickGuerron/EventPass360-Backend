# Pruebas de integración con PostgreSQL (Docker)

Las pruebas de integración se ejecutan contra un PostgreSQL efímero en Docker. **Nunca apuntan a
Supabase**: la base de prueba escucha solo en `127.0.0.1:5433` y su nombre es `eventpass_test`.

## Requisitos

- Docker Desktop abierto y con el motor activo (`docker info` responde).
- Python 3.10+ con las dependencias del backend instaladas (ver la sección "Instalación").
- Puerto 5433 libre. Para cambiarlo: `$env:TEST_DB_PORT = "5544"` antes de los comandos.

## Flujo completo (PowerShell, desde `backend/`)

```powershell
# 1. Crear o arrancar el contenedor y esperar a que Postgres responda.
python 01_BaseDatos\scripts\test_db.py up

# 2. Preparar la base: verifica lo existente y crea solo lo que falta.
#    Orden: bootstrap.sql (roles y esquema) -> alembic upgrade head -> grants.sql -> semillas de prueba.
python 01_BaseDatos\scripts\test_db.py prepare

# 3. Apuntar TEST_DATABASE_URL al rol de pruebas (ver "Limitación de roles").
Invoke-Expression (python 01_BaseDatos\scripts\test_db.py env migrator)

# 4. Ejecutar las pruebas de integración de cada módulo.
foreach ($modulo in "03_API_Usuarios", "04_API_Eventos", "05_API_Promociones", "06_API_Facturacion") {
    Push-Location $modulo
    python -m pytest -q tests/integration
    Pop-Location
}

# 5. Al terminar, eliminar el contenedor y las credenciales locales (se pierden los datos).
python 01_BaseDatos\scripts\test_db.py down
```

Si repites `prepare` no pasa nada malo: cada paso verifica primero lo que ya existe. Las claves
de los roles se renuevan en cada `prepare` y se guardan en `01_BaseDatos/.env.test`, que está
ignorado por git.

## Qué hace cada comando

| Comando | Efecto |
|---|---|
| `up` | Crea el contenedor `eventpass-test-pg` (imagen `postgres:16-alpine`) o lo arranca si existe. Genera la clave del superusuario local. |
| `prepare` | Muestra el estado previo (roles, esquema, tablas). Ejecuta `bootstrap.sql`, renueva claves de roles, migra con Alembic (`MIGRATION_DATABASE_URL` del rol migrador), verifica tablas, aplica `grants.sql` y asegura los roles de prueba `ADMIN` y `CLIENTE`. |
| `env <servicio>` | Imprime la línea `$env:TEST_DATABASE_URL = "..."` para `usuarios`, `eventos`, `promociones`, `compras`, `facturacion` o `migrator`. |
| `down` | Elimina el contenedor y `01_BaseDatos/.env.test`. |

## Limitación de roles (decisión pendiente)

Las pruebas de integración de Eventos, Promociones y Facturación siembran y limpian datos en
tablas que su rol de servicio no puede modificar (por diseño, `grants.sql` no les da `DELETE` ni
`INSERT` sobre tablas ajenas). Por eso hoy se ejecutan con el rol **propietario**
(`eventpass_migrator`), que valida el comportamiento del código pero no los permisos de
servicio.

Para separar roles hay que:
1. Añadir `TEST_ADMIN_DATABASE_URL` (rol migrador) para semillas y limpieza en los fixtures.
2. Dejar `TEST_DATABASE_URL` con el rol de cada servicio.

Hasta entonces, Usuarios puede ejecutarse con su propio rol (`env usuarios`); los demás no.

## Resultados verificados

Con `prepare` y el rol migrador, sobre PostgreSQL 16 en Docker:

| Módulo | Pruebas de integración |
|---|---|
| 03 Usuarios | 4 passed |
| 04 Eventos | 11 passed (incluye concurrencia de stock) |
| 05 Promociones | 15 passed (incluye CP-17: solape y concurrencia) |
| 06 Facturación | 5 passed |

Pruebas sin base de datos (siempre aplican):

```powershell
python -m pytest -q 01_BaseDatos/tests   # desde backend/
```

## Instalación del entorno

Desde `backend/`, con un venv activo (la instalación debe hacerse desde cada carpeta de
módulo porque sus `requirements*.txt` usan rutas relativas):

```powershell
python -m pip install -c constraints.txt -e shared_backend -r 01_BaseDatos\requirements.txt pytest ruff
cd 03_API_Usuarios
python -m pip install -c ..\constraints.txt -e ..\shared_backend -r requirements-dev.txt
cd ..
```

Repite el `pip install` de cada módulo que vayas a probar.

## Migración de la base compartida (Supabase)

No ejecutar desde estas pruebas. La revisión `0002_fix_promociones_exclusion` corrige un
desbordamiento de la restricción de promociones sin máximo. Si Supabase está en `0001`, debe
aplicarse con `alembic upgrade head` usando `MIGRATION_DATABASE_URL` del rol migrador, previa
autorización y respaldo. Esta prueba no toca Supabase.
