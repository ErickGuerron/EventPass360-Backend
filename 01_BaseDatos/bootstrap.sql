-- Preparación administrativa única del esquema de aplicación EventPass 360.
-- Ejecutar UNA vez con el rol administrador de Supabase (SQL editor), antes de la migración.
-- Crea roles y permisos de esquema. NO contiene contraseñas: se establecen aparte con
-- ALTER ROLE ... PASSWORD (ver README), fuera del repositorio.
-- Después de bootstrap, ejecutar: alembic upgrade head (con eventpass_migrator)
-- y luego grants.sql (permisos de tabla, que requieren que las tablas existan).

CREATE SCHEMA IF NOT EXISTS eventpass;

-- Roles: uno de migración (DDL) y uno por servicio (DML sobre sus tablas).
DO $$
DECLARE
    rol text;
BEGIN
    FOREACH rol IN ARRAY ARRAY[
        'eventpass_migrator',
        'eventpass_usuarios',
        'eventpass_eventos',
        'eventpass_promociones',
        'eventpass_compras',
        'eventpass_facturacion'
    ]
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE format('CREATE ROLE %I LOGIN NOINHERIT', rol);
        END IF;
    END LOOP;
END
$$;

-- El esquema no es visible para roles públicos.
REVOKE ALL ON SCHEMA eventpass FROM PUBLIC;

-- Migración: crea y posee los objetos del esquema.
GRANT USAGE, CREATE ON SCHEMA eventpass TO eventpass_migrator;

-- Servicios: solo USAGE sobre el esquema; los permisos de tabla están en grants.sql.
GRANT USAGE ON SCHEMA eventpass TO
    eventpass_usuarios,
    eventpass_eventos,
    eventpass_promociones,
    eventpass_compras,
    eventpass_facturacion;
