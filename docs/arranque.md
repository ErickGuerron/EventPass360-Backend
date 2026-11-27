# Arranque del backend

## Estado actual: no hay orquestador

El requisito (§21, AGENTS §2) prevé un CLI `python manage.py up|down|status|start|stop|restart|logs|health`
con un supervisor persistente. **Todavía no existe.** Hoy hay que levantar cada proceso a mano, en
su propia terminal. El gateway enruta hacia los servicios, pero no los arranca, no los reinicia y no
sabe si están vivos (salvo por las respuestas HTTP que recibe).

Además, **los servicios no leen sus archivos `.env`.** Cada proceso lee solo variables del entorno
(`eventpass_common/config.py`). Los `.env.example` son plantillas; para que tengan efecto hay que
cargarlos en la terminal antes de arrancar el proceso (ver "Cargar variables").

Solo `01_BaseDatos/migrations` carga `01_BaseDatos/.env`, y únicamente para las migraciones.

## Procesos

| Proceso | Carpeta | Puerto | Variable de puerto | Necesita base de datos |
|---|---|---:|---|---|
| Gateway | `gateway/` | 8080 | `GATEWAY_PORT` | No |
| Compras | `02_API_Compras/` | 5000 | `COMPRAS_PORT` | No (P0) |
| Usuarios | `03_API_Usuarios/` | 5001 | `USUARIOS_PORT` | Sí |
| Eventos | `04_API_Eventos/` | 5002 | `EVENTOS_PORT` | Sí |
| Promociones | `05_API_Promociones/` | 5003 | `PROMOCIONES_PORT` | Sí |
| Facturación | `06_API_Facturacion/` | 5004 | `FACTURACION_PORT` | Sí |

Cada proceso se arranca con `python app.py` desde su carpeta. Escucha en `127.0.0.1` salvo que
cambies `<SERVICIO>_HOST`.

## Variables por proceso

Ver los `.env.example` de cada carpeta para la lista completa. Las mínimas:

- **Todos los APIs:** `JWT_PUBLIC_KEY`, `JWT_ISSUER`, `JWT_AUDIENCE`, y `<SERVICIO>_PORT` si no usas el puerto por defecto.
- **Usuarios:** además `DATABASE_URL` (rol `eventpass_usuarios`) y `JWT_PRIVATE_KEY`. Sin la clave privada no arranca.
- **Eventos, Promociones y Facturación:** además `DATABASE_URL` con su rol de servicio, y `INTERNAL_SERVICE_TOKEN` (mínimo 16 caracteres; provisional).
- **Compras:** `EVENTOS_URL`, `PROMOCIONES_URL` e `INTERNAL_SERVICE_TOKEN`, igual que en Promociones.
- **Gateway:** `COMPRAS_BASE_URL`, `USUARIOS_BASE_URL`, `EVENTOS_BASE_URL`, `PROMOCIONES_BASE_URL`, `FACTURACION_BASE_URL`. Si no las defines, usa `http://127.0.0.1:<puerto>`.

Las claves JWT van en una sola línea con `\n` literales (ver `docs/pruebas-integracion.md` y los
`.env.example`).

## Cargar variables

Para cargar un `.env` en la sesión actual de PowerShell, antes de `python app.py`:

```powershell
function Import-DotEnv([string]$Path) {
    foreach ($linea in Get-Content $Path) {
        $linea = $linea.Trim()
        if ($linea -eq "" -or $linea.StartsWith("#") -or -not $linea.Contains("=")) { continue }
        $clave, $valor = $linea -split "=", 2
        Set-Item -Path "env:$($clave.Trim())" -Value $valor.Trim().Trim('"').Trim("'")
    }
}
```

Úsala con el `.env` real de cada carpeta (el que no se versiona):

```powershell
cd 03_API_Usuarios
Import-DotEnv .\.env
python app.py
```

Cada proceso necesita su propia terminal (o su propia sesión): la variable queda solo en la terminal
donde se cargó.

## Arranque manual (orden recomendado)

Orden: primero los servicios de los que dependen los demás, después el gateway.

1. **Eventos, Promociones, Usuarios, Facturación** (requieren base de datos y claves)
2. **Compras** (depende de Eventos y Promociones para cotizar)
3. **Gateway** (enruta a los demás; arranca aunque algún upstream esté caído)

Ejemplo de la terminal de Eventos:

```powershell
cd C:\...\EventPass360\backend\04_API_Eventos
Import-DotEnv .\.env
python app.py
```

Repite en cada terminal con su carpeta y su `.env`.

## Verificar que están arriba

```powershell
Invoke-RestMethod http://127.0.0.1:5002/health/live    # proceso vivo
Invoke-RestMethod http://127.0.0.1:5002/health/ready   # dependencias propias listas
Invoke-RestMethod http://127.0.0.1:8080/health/live    # gateway
```

`/health/ready` responde 503 cuando una dependencia propia no está lista (por ejemplo, la base de
datos). Compras en P0 no tiene chequeo de base de datos: si está vivo, está listo.

Para la cadena completa, el E2E de cotización levanta los tres procesos clave por su cuenta:

```powershell
python scripts\e2e_cotizacion.py   # requiere la base de pruebas de docs/pruebas-integracion.md
```

## Detener

- Ctrl+C en la terminal del proceso, o cerrar la terminal.
- No hay `down` global: detén cada proceso.

## Qué NO existe todavía (respecto a la planeación)

- `manage.py` y el CLI `up`, `down`, `status`, `start`, `stop`, `restart`, `logs`, `health`.
- Supervisor persistente, registro de procesos, detección de puertos ocupados y de procesos ajenos.
- `db status|upgrade|check` y `up --migrate` (hoy las migraciones se ejecutan con `python -m alembic`).
- Health agregado del sistema y reinicio individual de servicios.
- CORS del gateway y rate limit de login.

Los chequeos que sí existen son los de cada servicio (`/health/live` y `/health/ready`) y el
proxy del gateway, que traduce los fallos de upstream a 503, 504 y 502.

## Próximo paso propuesto

Implementar el orquestador según §21: `manage.py` con un supervisor local persistente, que levante
los seis procesos con sus variables (leyendo un único `.env` raíz y repartiendo a cada proceso solo
las suyas), y que exponga `up`, `down`, `status`, `start`, `stop`, `restart`, `logs` y `health`.
Es una unidad de trabajo propia, con sus pruebas de arranque, parada y puertos ocupados (CP-21 a CP-28).
