-- Preparación administrativa única del esquema de aplicación.
-- Ejecutar con un rol administrador en la base de pruebas o de la entrega; nunca desde un servicio.
-- Las contraseñas de los roles de migración (DDL) y de ejecución (DML) se crean fuera del repositorio.

CREATE SCHEMA IF NOT EXISTS eventpass;

-- El esquema no es visible para roles públicos; el acceso se concede por rol de servicio.
REVOKE ALL ON SCHEMA eventpass FROM PUBLIC;
