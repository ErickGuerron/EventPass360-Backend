# AGENTS.md — EventPass 360

Instrucciones obligatorias para agentes de desarrollo en todo el repositorio. Leer antes de editar. La especificación `EventPass360_Requisitos_v2.1.md` define requisitos y decisiones; `Fase1.pdf` prevalece en obligaciones académicas. Las instrucciones locales pueden concretar, no contradecir, estas reglas. No inventar funcionalidades, resultados de pruebas ni cambiar decisiones arquitectónicas sin justificación y autorización cuando afecten al alcance.

## 0. Ubicaciones reales del repositorio

- Backend: `backend/` (cinco APIs, `gateway/`, `shared_backend/`, `01_BaseDatos/`).
- Flutter (móvil y web): `frontend/` en la raíz de `EventPass360/`. La especificación la nombra `07_Aplicativo_Flutter/` (§13 y §15); ante esa referencia, usar `frontend/`.
- `08_Facturas/`, `09_Evidencias/`, `orchestrator/` y `manage.py` todavía no existen: no asumir que están ni crearlos sin pedirlo.

## 1. Método de trabajo y reutilización

- AG-01: Antes de programar, inspeccionar el código, contratos, pruebas e inventario `docs/components.md` (si existe). Identificar la feature/slice de referencia, qué reutilizar y qué comportamiento es nuevo. Si aún no existe referencia, crear una pequeña y documentarla tras probarla.
- AG-02: Mantener alta cohesión, bajo acoplamiento, localidad de cambio y encapsulación. Una nueva funcionalidad debe poder añadirse principalmente en su módulo, con registros explícitos en los puntos de composición. Justificar cambios en módulos no relacionados.
- AG-03: Aplicar SOLID, DRY, KISS, YAGNI y composición sobre herencia. No crear interfaces, capas o clases base sin necesidad real. No duplicar comportamiento estable, ni unificar reglas de dominios distintos solo por similitud superficial.
- AG-04: Prohibidos God Object, spaghetti code, dependencias circulares, service locator global, abstracciones universales, imports privados entre módulos y lógica de negocio en infraestructura. Preferir funciones pequeñas, nombres expresivos, tipos y dependencias explícitas.
- AG-05: Reutilizar estructura de funcionalidades existentes como plantilla, adaptando modelos, reglas y contratos. Extraer componentes genéricos solo cuando su API sea estable y agnóstica del contexto. No copiar autenticación, transporte, manejo de errores, validación transversal ni estilos. Documentar dependencias mínimas para reutilización externa.
- AG-06: Cambios en componentes compartidos requieren identificar consumidores, preservar compatibilidad o migrarlos explícitamente y ejecutar regresión. No cambiar firmas públicas silenciosamente.

## 7. Procedimiento para añadir una funcionalidad

1. Identificar requisito, propietario, permisos y criterio de aceptación.
2. Inspeccionar feature/slice de referencia y componentes existentes; definir cambios mínimos y contrato REST.
3. Si cambia persistencia, crear revisión Alembic conforme a sección 5.
4. Implementar slice y registrar blueprint y rutas de gateway cuando corresponda; añadir pruebas.
5. Implementar feature Flutter con componentes existentes; registrar rutas y permisos en app.
6. Probar casos normales, errores, autorización y regresión de consumidores compartidos; actualizar inventario y documentación.

## 8. Verificación y Definition of Done

- Ejecutar desde raíz `ruff check .`, `ruff format --check .` y pytest según configuración; desde `frontend/`, `flutter analyze` y `flutter test`. Si no están configurados, documentarlo y no afirmar éxito. Añadir controles de imports Python/Dart, ausencia de ciclos y tests de contratos donde sea viable.
- Para persistencia ejecutar pruebas de Alembic en base desechable: único head, upgrade desde vacío y revisión anterior, check, preservación de datos y downgrade solo cuando reversible. Probar snapshot SQL y semillas cuando cambien.
- Probar componentes reutilizables en dos contextos, handlers con fakes, controllers sin red, errores HTTP, concurrencia de stock, idempotencia y fallos parciales del supervisor según el cambio. No sacrificar funcionalidad académica por refactorizaciones cosméticas.
- Mantener nueve carpetas de entrega, cinco APIs con requirements/configuración ejemplo y Flutter completo; incluir scripts SQL, migraciones, facturas y evidencias. Excluir secretos, .venv, build, logs sensibles y tokens completos.
- Al finalizar informar archivos cambiados, decisiones, reutilización, pruebas realmente ejecutadas con resultados, limitaciones y excepciones justificadas. No declarar implementación o pruebas que no se han realizado. Una funcionalidad no está terminada solo por compilar.
## 2. Arquitectura y límites del backend

- Mantener cinco procesos Flask: compras 5000, usuarios 5001, eventos 5002, promociones 5003, facturación 5004; gateway Python 8080. Comunicación entre servicios exclusivamente HTTP REST. Supabase PostgreSQL compartido con propiedad lógica de tablas; ningún servicio lee o modifica tablas ajenas directamente. No importar código de negocio ni modelos ORM de otro servicio.
- Vertical Slice por caso de uso. Una slice típica contiene route, schema/DTO, handler y adaptador/puerto cuando aporte valor. Mantener dominio independiente de Flask y persistencia. Las rutas validan, autorizan y delegan; no contienen SQL ni reglas comerciales. Repositorios específicos, no BaseRepository/BaseService universal.
- App factory, Blueprints e inyección explícita en el punto de composición. El paquete `shared_backend` contiene exclusivamente capacidades técnicas reutilizables: JWT, errores, logging, configuración, cliente HTTP, paginación y utilidades de persistencia. No importa servicios ni contiene reglas de compra o catálogos. Cada servicio conserva su configuración, dependencias y arranque independiente.
- SQLAlchemy 2.x + psycopg 3 para PostgreSQL. Usar consultas parametrizadas, transacciones acotadas y pool limitado. No compartir sesiones/conexiones entre procesos. No usar floats para dinero; Decimal y ROUND_HALF_UP según reglas oficiales.
- API Gateway Flask + httpx: rutas explícitas, timeouts, correlación, CORS, validación inicial y proxy de JSON/XML/PDF. No lógica de negocio ni BD. No confiar en URLs de upstream suministradas por clientes. Los servicios validan permisos también.
- Orquestador Python CLI/supervisor persistente Windows/Linux, sin Docker, Nginx ni Kubernetes. `up/down/status/start/stop/restart/logs/health` administran únicamente procesos propios. No auto-reiniciar servicios detenidos deliberadamente. Usar subprocess sin shell, comprobar identidad y puertos, no matar procesos ajenos. Health live/ready independientes y errores controlados ante fallos parciales.

## 5. Alembic y base de datos

- Un único historial de migraciones en `01_BaseDatos/migrations/`; Alembic es fuente de verdad del esquema. No crear historiales por servicio. Mantener metadatos propietarios importables sin iniciar aplicaciones; agregar metadatos solo en la herramienta de migraciones. No introducir imports cruzados de lógica de negocio.
- Para todo cambio de esquema: modificar el modelo propietario, generar o escribir revisión, inspeccionar upgrade/downgrade, comprobar FK, constraints, índices, permisos y preservación de datos, probar actualización y actualizar `esquema.sql`. No editar migraciones ya aplicadas; crear revisión correctiva. Mantener un único head y merges explícitos.
- Prohibidos create_all en arranque, DDL manual no versionado, credenciales en alembic.ini, stamp para ocultar divergencias y migraciones automáticas desde cada API. No modificar objetos internos de Supabase. Filtrar esquema administrado en autogenerate. Separar usuario DDL de usuarios DML y usar TLS.
- `python manage.py up` solo comprueba compatibilidad. `python manage.py db upgrade` o `up --migrate` ejecutan migraciones explícitas y serializadas; abortar si fallan. No ejecutar contra base compartida/real, downgrade destructivo, borrado o reset sin autorización expresa y respaldo cuando corresponda. No detener servicios activos sin autorización. No ejecutar migraciones simultáneas; exclusión local y de BD si hay múltiples ejecutores.
- Mantener `esquema.sql` y `datos.sql` para el PDF. Snapshot derivado de head, no segunda fuente de verdad. Semillas ficticias y reproducibles sin sobrescribir datos comerciales. Probar caminos alternativos Alembic o SQL desde vacío; no ejecutar ambos en la misma base.

Comandos previstos desde raíz (requieren dependencias y base de pruebas configuradas):

```bash
python -m alembic -c 01_BaseDatos/alembic.ini current --verbose
python -m alembic -c 01_BaseDatos/alembic.ini heads
python -m alembic -c 01_BaseDatos/alembic.ini revision --autogenerate -m "descripcion_del_cambio"
python -m alembic -c 01_BaseDatos/alembic.ini upgrade head
python -m alembic -c 01_BaseDatos/alembic.ini check
```

Autogenerate requiere revisión humana; no ejecutar la creación de revisión si no hay cambio estructural. `check` no detecta toda clase de cambios (funciones, triggers u otros objetos específicos requieren controles propios).

## 6. Seguridad y reglas de negocio

- Verificar JWT (firma, expiración, emisor y audiencia según configuración), RBAC y propiedad de recursos en cada operación protegida. Registro público siempre CLIENTE. Hash seguro de contraseña; nunca loguear tokens, contraseñas o DSN. Usar configuración externa, .env.example y mínimo privilegio.
- El backend obtiene precios y promociones activas del servidor. Descuento por cantidad total del carrito, IVA académico 15 % después del descuento, redondeo mitad hacia arriba a dos decimales. Rangos dinámicos sin solapamientos. No confiar en precios/totales del cliente.
- Stock transaccional no negativo, idempotencia durable por solicitud y operaciones remotas, compra y factura sin duplicados. Saga simplificada con progreso persistente y recuperación/compensación idempotente. No marcar compra incompleta como finalizada. Preservar historial; no eliminar compras ni facturas libremente. XML y PDF comparten número y snapshot monetario.
- Respetar códigos 400, 401, 403, 409 y errores de disponibilidad; no revelar detalles internos. No ampliar alcance a pagos reales o SRI.
