-- Permisos de tabla y secuencia por servicio. Ejecutar DESPUÉS de: alembic upgrade head.
-- Requiere que bootstrap.sql ya haya creado los roles. Ejecutar con un rol administrador.
-- Mínimo privilegio: ningún servicio tiene DELETE (RN-09) ni DDL (CP-43).

-- Usuarios: roles y usuarios; la baja se hace por desactivación.
GRANT SELECT, INSERT, UPDATE ON eventpass.roles, eventpass.usuarios TO eventpass_usuarios;
GRANT USAGE ON SEQUENCE eventpass.roles_id_seq, eventpass.usuarios_id_seq TO eventpass_usuarios;

-- Eventos: catálogos, tipos de entrada, stock y operaciones de stock idempotentes.
GRANT SELECT, INSERT, UPDATE ON eventpass.categorias, eventpass.eventos,
    eventpass.tipos_entrada, eventpass.stock_operaciones TO eventpass_eventos;
GRANT USAGE ON SEQUENCE eventpass.categorias_id_seq, eventpass.eventos_id_seq,
    eventpass.tipos_entrada_id_seq, eventpass.stock_operaciones_id_seq TO eventpass_eventos;
-- Borrado de tipos de entrada: RN-09 se cumple con la FK detalle_compra -> tipos_entrada
-- (ON DELETE RESTRICT), que impide borrar tipos ya vendidos.
GRANT DELETE ON eventpass.tipos_entrada TO eventpass_eventos;

-- Promociones: reglas dinámicas.
GRANT SELECT, INSERT, UPDATE ON eventpass.promociones TO eventpass_promociones;
GRANT USAGE ON SEQUENCE eventpass.promociones_id_seq TO eventpass_promociones;

-- Compras: compra, detalle y progreso de la saga.
GRANT SELECT, INSERT, UPDATE ON eventpass.compras, eventpass.detalle_compra TO eventpass_compras;
GRANT USAGE ON SEQUENCE eventpass.compras_id_seq, eventpass.detalle_compra_id_seq
    TO eventpass_compras;

-- Facturación: documentos; UPDATE solo para la anulación del estado de la factura.
GRANT SELECT, INSERT, UPDATE ON eventpass.facturas TO eventpass_facturacion;
GRANT USAGE ON SEQUENCE eventpass.facturas_id_seq, eventpass.factura_numero_seq
    TO eventpass_facturacion;
