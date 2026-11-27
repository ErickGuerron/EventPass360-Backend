"""Datos semilla ficticios de EventPass360 para probar Flutter y las APIs.

Uso (desde backend/, con un entorno que tenga psycopg y argon2-cffi):

    SEED_DATABASE_URL="<DSN postgresql+psycopg:// del rol DML, con sslmode=require>" \
        python 01_BaseDatos/scripts/seed_datos.py

Reglas:
- Reejecutable: cada fila se inserta solo si falta (claves únicas o búsqueda por nombre).
- No modifica stock, compras ni facturas existentes. No cambia la contraseña de un usuario
  que ya existe.
- Contraseñas: si SEED_ADMIN_PASSWORD o SEED_CLIENT_PASSWORD existen (mínimo 12 caracteres),
  se usan; si no, se generan al ejecutar. Solo se guarda el hash Argon2id; las generadas se
  imprimen una vez.
- Datos ficticios. Nunca contienen credenciales reales ni se guardan en el repositorio.
"""

from __future__ import annotations

import os
import secrets
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

import psycopg
from argon2 import PasswordHasher

MIN_PASSWORD_LENGTH = 12
DSN_ENV = "SEED_DATABASE_URL"
_HASHER = PasswordHasher()


@dataclass(frozen=True, slots=True)
class SeedUser:
    rol: str
    nombre: str
    correo: str
    password_env: str


@dataclass(frozen=True, slots=True)
class SeedEvent:
    categoria: str
    nombre: str
    descripcion: str
    lugar: str
    fecha: str  # ISO 8601 con desplazamiento
    imagen_slug: str
    latitud: Decimal
    longitud: Decimal


ROLES: tuple[str, ...] = ("ADMIN", "CLIENTE")

USERS: tuple[SeedUser, ...] = (
    SeedUser("ADMIN", "Administrador de prueba", "admin@eventpass360.local", "SEED_ADMIN_PASSWORD"),
    SeedUser("CLIENTE", "Cliente de prueba", "cliente@eventpass360.local", "SEED_CLIENT_PASSWORD"),
)

# (nombre, theme_key). "Teatro" queda sin eventos a propósito: muestra el estado vacío.
CATEGORIES: tuple[tuple[str, str], ...] = (
    ("Conciertos", "electric_night"),
    ("Conferencias", "sunset_horizon"),
    ("Deportes", "hyper_lime_pulse"),
    ("Festivales", "holographic_vapor"),
    ("Teatro", "electric_night"),
)

EVENTS: tuple[SeedEvent, ...] = (
    SeedEvent(
        "Conciertos",
        "Noche Eléctrica",
        "Concierto de música electrónica en vivo.",
        "Arena Norte",
        "2026-12-12T19:00:00-05:00",
        "noche-electrica",
        Decimal("-0.110200"),
        Decimal("-78.480100"),
    ),
    SeedEvent(
        "Conciertos",
        "Acústico en la Plaza",
        "Set acústico al aire libre.",
        "Plaza Mayor",
        "2026-12-19T18:30:00-05:00",
        "acustico-plaza",
        Decimal("-0.220100"),
        Decimal("-78.512300"),
    ),
    SeedEvent(
        "Conferencias",
        "Cumbre de Software 2026",
        "Charlas sobre arquitectura distribuida.",
        "Centro de Convenciones",
        "2026-12-05T09:00:00-05:00",
        "cumbre-software",
        Decimal("-0.181300"),
        Decimal("-78.467800"),
    ),
    SeedEvent(
        "Conferencias",
        "Foro de Datos Abiertos",
        "Datos abiertos y transparencia.",
        "Auditorio Central",
        "2026-12-16T10:00:00-05:00",
        "foro-datos",
        Decimal("-0.201500"),
        Decimal("-78.490200"),
    ),
    SeedEvent(
        "Deportes",
        "Clásico Barrial de Fútbol",
        "Partido amistoso de fútbol.",
        "Estadio Barrial",
        "2026-12-08T16:00:00-05:00",
        "clasico-futbol",
        Decimal("-0.150900"),
        Decimal("-78.440700"),
    ),
    SeedEvent(
        "Deportes",
        "Maratón Ciudad Verde",
        "Carrera de 10 km por el parque.",
        "Parque Metropolitano",
        "2026-12-20T07:00:00-05:00",
        "maraton-verde",
        Decimal("-0.170600"),
        Decimal("-78.484500"),
    ),
    SeedEvent(
        "Festivales",
        "Festival Holográfico",
        "Arte visual y música en la noche.",
        "Explanada Sur",
        "2026-12-27T17:00:00-05:00",
        "festival-holografico",
        Decimal("-0.260800"),
        Decimal("-78.537600"),
    ),
    SeedEvent(
        "Festivales",
        "Feria de Luces",
        "Feria de artesanía y luces.",
        "Parque de las Luces",
        "2027-01-03T15:00:00-05:00",
        "feria-luces",
        Decimal("-0.190400"),
        Decimal("-78.501900"),
    ),
)

# (tipo, precio, stock) por evento.
TICKET_TYPES: tuple[tuple[str, Decimal, int], ...] = (
    ("General", Decimal("25.00"), 100),
    ("VIP", Decimal("60.00"), 20),
)

# (cantidad_min, cantidad_max o None, porcentaje). Rangos sin solapamiento.
# Tramos iniciales de RN-02 (requisitos): 1–2 = 0 %, 3–4 = 5 %, 5–9 = 10 %, 10+ = 15 %.
PROMOTIONS: tuple[tuple[int, int | None, Decimal], ...] = (
    (1, 2, Decimal("0.00")),
    (3, 4, Decimal("5.00")),
    (5, 9, Decimal("10.00")),
    (10, None, Decimal("15.00")),
)


def image_url(slug: str) -> str:
    """Imagen de marcador de posición estable por evento (no es una foto del evento real)."""
    return f"https://picsum.photos/seed/{slug}/800/450"


def _connection_url(raw: str) -> str:
    if not raw:
        raise SystemExit(f"Define {DSN_ENV} con el DSN del rol DML (ver la cabecera del script).")
    return raw.replace("postgresql+psycopg://", "postgresql://", 1)


def _password_for(user: SeedUser) -> tuple[str, bool]:
    """Devuelve (contraseña, generada). Una contraseña del entorno debe tener la longitud mínima."""
    provided = os.environ.get(user.password_env, "")
    if provided:
        if len(provided) < MIN_PASSWORD_LENGTH:
            raise SystemExit(
                f"{user.password_env} debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
            )
        return provided, False
    return secrets.token_urlsafe(12), True


def _ensure_role(cur: psycopg.Cursor, nombre: str) -> int:
    cur.execute(
        "INSERT INTO eventpass.roles (nombre, activo) VALUES (%s, true) "
        "ON CONFLICT (nombre) DO NOTHING",
        (nombre,),
    )
    cur.execute("SELECT id FROM eventpass.roles WHERE nombre = %s", (nombre,))
    return cur.fetchone()[0]


def _ensure_user(cur: psycopg.Cursor, user: SeedUser, rol_id: int) -> str | None:
    """Crea el usuario si falta. Devuelve la contraseña generada para imprimirla, o None."""
    cur.execute("SELECT 1 FROM eventpass.usuarios WHERE correo = %s", (user.correo,))
    if cur.fetchone() is not None:
        return None
    password, generated = _password_for(user)
    cur.execute(
        "INSERT INTO eventpass.usuarios (rol_id, nombre, correo, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, 'ACTIVO')",
        (rol_id, user.nombre, user.correo, _HASHER.hash(password)),
    )
    return password if generated else ""


def _ensure_category(cur: psycopg.Cursor, nombre: str, theme_key: str) -> int:
    cur.execute(
        "INSERT INTO eventpass.categorias (nombre, estado, theme_key) VALUES (%s, 'ACTIVO', %s) "
        "ON CONFLICT (nombre) DO NOTHING",
        (nombre, theme_key),
    )
    cur.execute("SELECT id FROM eventpass.categorias WHERE nombre = %s", (nombre,))
    return cur.fetchone()[0]


def _ensure_event(cur: psycopg.Cursor, categoria_id: int, event: SeedEvent) -> int:
    cur.execute(
        "SELECT id FROM eventpass.eventos WHERE categoria_id = %s AND nombre = %s",
        (categoria_id, event.nombre),
    )
    row = cur.fetchone()
    if row is not None:
        return row[0]
    cur.execute(
        "INSERT INTO eventpass.eventos "
        "(categoria_id, nombre, descripcion, lugar, fecha, imagen_url, estado, latitud, longitud) "
        "VALUES (%s, %s, %s, %s, %s, %s, 'ACTIVO', %s, %s) RETURNING id",
        (
            categoria_id,
            event.nombre,
            event.descripcion,
            event.lugar,
            event.fecha,
            image_url(event.imagen_slug),
            event.latitud,
            event.longitud,
        ),
    )
    return cur.fetchone()[0]


def _ensure_ticket_types(cur: psycopg.Cursor, evento_id: int) -> None:
    # ON CONFLICT no repone stock: un tipo existente conserva su stock actual.
    for tipo, precio, stock in TICKET_TYPES:
        cur.execute(
            "INSERT INTO eventpass.tipos_entrada (evento_id, tipo, precio, stock) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT (evento_id, tipo) DO NOTHING",
            (evento_id, tipo, precio, stock),
        )


def _ensure_promotion(
    cur: psycopg.Cursor, minimo: int, maximo: int | None, porcentaje: Decimal
) -> str:
    """Devuelve "creada", "ya existe" (mismo tramo activo) u "omitida" (solapa otro tramo)."""
    cur.execute(
        "SELECT 1 FROM eventpass.promociones "
        "WHERE estado = 'ACTIVO' AND cantidad_min = %s AND cantidad_max IS NOT DISTINCT FROM %s",
        (minimo, maximo),
    )
    if cur.fetchone() is not None:
        return "ya existe"
    # Mismo rango que la restricción ex_promociones_rangos_activos_sin_solape: si otro tramo
    # activo se solapa, este se omite en lugar de romper toda la semilla.
    cur.execute(
        "INSERT INTO eventpass.promociones (cantidad_min, cantidad_max, porcentaje, estado) "
        "SELECT %s, %s, %s, 'ACTIVO' "
        "WHERE NOT EXISTS ("
        "  SELECT 1 FROM eventpass.promociones p "
        "  WHERE p.estado = 'ACTIVO' "
        "    AND int8range(p.cantidad_min::bigint, p.cantidad_max::bigint + 1, '[)') "
        "        && int8range(%s::bigint, %s::bigint + 1, '[)')"
        ") RETURNING id",
        (minimo, maximo, porcentaje, minimo, maximo),
    )
    return "creada" if cur.fetchone() is not None else "omitida"


def seed(conn: psycopg.Connection) -> tuple[list[tuple[str, str]], Counter[str]]:
    """Inserta lo que falte.

    Devuelve los usuarios creados como (correo, contraseña) y el conteo de promociones.
    """
    created: list[tuple[str, str]] = []
    promotion_outcomes: Counter[str] = Counter()
    with conn.cursor() as cur:
        roles = {nombre: _ensure_role(cur, nombre) for nombre in ROLES}
        for user in USERS:
            password = _ensure_user(cur, user, roles[user.rol])
            if password is not None:
                created.append((user.correo, password))

        categories = {nombre: _ensure_category(cur, nombre, theme) for nombre, theme in CATEGORIES}
        for event in EVENTS:
            evento_id = _ensure_event(cur, categories[event.categoria], event)
            _ensure_ticket_types(cur, evento_id)

        for minimo, maximo, porcentaje in PROMOTIONS:
            promotion_outcomes[_ensure_promotion(cur, minimo, maximo, porcentaje)] += 1
    return created, promotion_outcomes


def main() -> int:
    url = _connection_url(os.environ.get(DSN_ENV, ""))
    try:
        with psycopg.connect(url, connect_timeout=8) as conn:
            created, promotion_outcomes = seed(conn)
    except psycopg.Error as exc:
        # Se muestra el tipo de error, no el DSN ni la contraseña.
        print(f"Seed fallido: {type(exc).__name__}. Nada quedó a medias (transacción revertida).")
        return 1
    print(
        f"Categorías: {len(CATEGORIES)} | Eventos: {len(EVENTS)} | Promociones: "
        f"{promotion_outcomes['creada']} creadas, {promotion_outcomes['ya existe']} ya existían, "
        f"{promotion_outcomes['omitida']} omitidas por solapar con otro tramo activo"
    )
    if created:
        print("Usuarios creados (la contraseña se muestra solo esta vez):")
        for correo, password in created:
            label = password if password else "(contraseña tomada de la variable de entorno)"
            print(f"  {correo}: {label}")
    else:
        print("Usuarios: ya existían; sus contraseñas no cambian.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
