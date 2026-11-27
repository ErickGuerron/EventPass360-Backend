# Orquestador local (`python manage.py`)

Administra solo los seis procesos que él arranca: gateway (8080) y las APIs de Compras (5000),
Usuarios (5001), Eventos (5002), Promociones (5003) y Facturación (5004). Requisito: §21 de la
especificación (ADR-005). Sin Flask ni dependencias nuevas: stdlib, y pytest para las pruebas.

## Uso

Desde la raíz del backend:

```bash
python manage.py up                 # supervisor + servicios en orden, espera readiness
python manage.py status             # supervisor y estado de cada servicio
python manage.py health             # /health/live y /health/ready con timeout corto
python manage.py stop eventos       # detiene solo ese servicio
python manage.py start eventos      # lo vuelve a arrancar
python manage.py restart compras
python manage.py logs facturacion --lines 100
python manage.py down               # detiene servicios gestionados y el supervisor
```

Servicios: `eventos`, `promociones`, `usuarios`, `facturacion`, `compras`, `gateway`.
Orden de arranque: eventos, promociones, usuarios, facturacion, compras, gateway.

Estados que muestra `status`: `detenido`, `iniciando`, `listo` (ready 200), `degradado`
(vivo sin ready 200 fuera del plazo de arranque) y `error` (caída inesperada, puerto ocupado o
no quedó listo a tiempo).

## Configuración: un único `.env` raíz

El archivo `.env` de la raíz del backend es la fuente de configuración. Está ignorado por git.
El orquestador lo lee y entrega a cada proceso **solo sus variables**, por su entorno. Los
procesos no leen `.env` por sí mismos.

Reglas de reparto (verificadas contra el código de cada servicio):

- `<SERVICIO>_DATABASE_URL` (Usuarios, Eventos, Promociones, Facturación) se entrega como
  `DATABASE_URL` solo a ese proceso. Una `DATABASE_URL` sin prefijo se ignora.
- `JWT_PRIVATE_KEY` solo recibe Usuarios.
- `JWT_PUBLIC_KEY`, `JWT_ISSUER`, `JWT_AUDIENCE` van a las APIs (no al gateway).
- `INTERNAL_SERVICE_TOKEN` va a Compras, Eventos, Promociones y Facturación.
- `EVENTOS_URL` y `PROMOCIONES_URL` van a Compras.
- `<SERVICIO>_BASE_URL` (cinco) van al gateway.
- `<SERVICIO>_HOST` y `<SERVICIO>_PORT` van a su proceso. `LOG_LEVEL` va a todos.

Cada proceso recibe además solo las variables mínimas del sistema (`SYSTEMROOT`, `PATH`, `TEMP`,
`TMP` en Windows; `PATH`, `HOME` en Linux) y `PYTHONUNBUFFERED=1`. Nunca recibe `PYTHONPATH` ni
variables ajenas del shell.

Plantilla sin valores reales (copiar a `.env` y sustituir cada marcador `<...>`):

```dotenv
LOG_LEVEL=INFO

COMPRAS_HOST=127.0.0.1
COMPRAS_PORT=5000
USUARIOS_HOST=127.0.0.1
USUARIOS_PORT=5001
EVENTOS_HOST=127.0.0.1
EVENTOS_PORT=5002
PROMOCIONES_HOST=127.0.0.1
PROMOCIONES_PORT=5003
FACTURACION_HOST=127.0.0.1
FACTURACION_PORT=5004
GATEWAY_HOST=127.0.0.1
GATEWAY_PORT=8080

USUARIOS_DATABASE_URL=<DSN postgresql+psycopg:// del rol de Usuarios>
EVENTOS_DATABASE_URL=<DSN postgresql+psycopg:// del rol de Eventos>
PROMOCIONES_DATABASE_URL=<DSN postgresql+psycopg:// del rol de Promociones>
FACTURACION_DATABASE_URL=<DSN postgresql+psycopg:// del rol de Facturación>

JWT_PUBLIC_KEY=<clave pública EC P-256 en una línea, saltos como \n>
JWT_PRIVATE_KEY=<clave privada EC P-256 en una línea; solo la recibe Usuarios>
JWT_ISSUER=<emisor acordado>
JWT_AUDIENCE=<audiencia acordada>
INTERNAL_SERVICE_TOKEN=<token interno compartido, mínimo 16 caracteres>

EVENTOS_URL=http://127.0.0.1:5002
PROMOCIONES_URL=http://127.0.0.1:5003
COMPRAS_BASE_URL=http://127.0.0.1:5000
USUARIOS_BASE_URL=http://127.0.0.1:5001
EVENTOS_BASE_URL=http://127.0.0.1:5002
PROMOCIONES_BASE_URL=http://127.0.0.1:5003
FACTURACION_BASE_URL=http://127.0.0.1:5004
```

## Estado y procesos

Todo lo generado vive en `.orchestrator/` (ignorado por git):

- `state.json`: PID, identidad de inicio, comando, host y puerto de cada servicio; si fue
  detenido deliberadamente; el puerto y el token del canal de control del supervisor.
- `supervisor.lock`, `up.lock`: locks de archivo que impiden supervisores duplicados y arranques
  concurrentes.
- `logs/<servicio>.log` y `logs/supervisor.log`.

El supervisor es un proceso persistente, separado de los servicios. Escucha solo en
`127.0.0.1` en un puerto efímero. Cada petición del CLI presenta el token en
`Authorization: Bearer` o en `X-Control-Token`. El canal no se publica por el gateway.

Reglas que hace cumplir el código:

- **Identidad antes de señalar.** Un PID se termina solo si su identidad de inicio coincide con
  la registrada (`/proc/<pid>/stat` en Linux, `GetProcessTimes` en Windows).
- **Parada ordenada.** SIGTERM, espera de 10 s y SIGKILL solo si sigue vivo. En Linux cada
  servicio está en su propio grupo de sesión y la señal va al grupo.
- **Puertos.** Antes de arrancar se comprueba que el puerto está libre. Si está ocupado por un
  proceso no gestionado, el servicio queda en `error` y no se toca el proceso ajeno.
- **Sin auto-reinicio.** Un servicio detenido con `stop` o `down` no vuelve a arrancar. Una
  caída inesperada queda registrada como `error`; no se reinicia sin orden.
- **Sin shell.** Los procesos se lanzan con lista de argumentos y `shell=False`.

## Pruebas

```bash
python -m pytest -q orchestrator/tests
```

Las pruebas de integración usan seis procesos falsos con `/health/live` y `/health/ready`
(`orchestrator/tests/fake_service.py`). Sus puertos los asigna el sistema y su estado va a
directorios temporales fuera del repositorio.

## Fuera de alcance (no implementado)

- `db status|upgrade|check` y `up --migrate` (§23.4).
- `logs --follow`: el comando lee las últimas N líneas del archivo.
- Rate limit y CORS.
- En Windows la terminación es directa (`TerminateProcess`): Waitress no tiene manejador de
  señales de parada, así que el paso de SIGTERM equivale a terminar el proceso.
