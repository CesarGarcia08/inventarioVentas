# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Unreleased]

### Fixed

- El backend arranca en Windows aunque el Control de aplicaciones bloquee los archivos compilados de SQLAlchemy: se instala el paquete oficial en Python puro, misma versión (issue #28).

### Added

- Reportes (solo administrador): `GET /api/reportes/ventas-por-dia`, `/mas-vendidos` y `/valor-inventario` (RN-24). Los totales restan las devoluciones, cada devolución cuenta en su propio día de `America/Panama`, `mas-vendidos` usa unidades netas por producto (por id) o por talla con filtro de categoría y `limite`, y `valor-inventario` suma stock por costo y por precio de venta de todas las variantes. Las cifras de cada reporte salen de una sola sentencia SQL. Nuevo índice `ix_devoluciones_fecha` (migración `0008`) para filtrar devoluciones por fecha. Reglas que la spec no fijaba (366 días máximo, `limite` hasta 100, grupos con unidades netas de 0 o menos omitidos, categoría inexistente 404) quedaron en `api.md` (issue #10).
- Devoluciones: tablas `devoluciones` y `detalle_devolucion` con la clave foránea `movimientos_inventario.devolucion_id` (migración `0007`), `POST /api/devoluciones`, `GET /api/devoluciones?venta_id=` y `GET /api/devoluciones/{id}` (ADM y VEN, sin costos); la devolución es total o parcial, en una o varias veces, atómica, con un movimiento `devolucion` por artículo, reembolso con los valores congelados de la venta (RN-15, la suma de las devoluciones es exactamente el total de la venta), `409 DEVOLUCION_EXCEDE_VENDIDO` y solo prendas en buen estado (RN-16). Bloquea la venta antes de leer lo ya devuelto, así que dos devoluciones simultáneas no superan lo vendido. `cantidad_devuelta` de cada artículo de la venta es ahora real (issue #9).
- Pruebas en un navegador real con Playwright (`npm run e2e`, `npm run e2e:ver`) sobre el Chrome instalado, en tamaño de escritorio y de celular; por ahora cubren la página de inicio y no corren en la integración continua (issue #28).
- Promociones: tabla `promociones` y la clave foránea `detalle_venta.promocion_id` (migración `0006`), `GET /api/promociones/vigentes` (ADM y VEN), `GET /api/promociones`, `POST /api/promociones` y `PATCH /api/promociones/{id}` (ADM, sin DELETE); la venta (`calcular` y registrar) aplica sola la mejor promoción vigente, de mayor `descuento_pct` y, en un empate, de menor `id` (RN-17, RN-18), con el piso de costo de RN-19. `detalle_venta.promocion_nombre` congela el nombre de la promoción al vender (RN-13). El reloj "hoy" de `America/Panama` es inyectable (`app/reloj.py`) y se lee una sola vez por venta (issue #8).
- Ventas: tablas `ventas` y `detalle_venta` con la clave foránea `movimientos_inventario.venta_id` (migración `0005`), `POST /api/ventas/calcular`, `POST /api/ventas`, `GET /api/ventas` y `GET /api/ventas/{id}`; subtotal, descuento, ITBMS y total con `Decimal` (RN-12), precio y costo congelados, venta atómica con un movimiento `venta` por artículo, `409 STOCK_INSUFICIENTE` y `PRODUCTO_INACTIVO`, sin costos para el vendedor y variable `ITBMS_PCT` (issue #7).
- Proveedores y compras: tablas `proveedores`, `compras` y `detalle_compra` con la clave foránea `movimientos_inventario.compra_id` (migración `0004`), `GET/POST /api/proveedores`, `PATCH /api/proveedores/{id}`, `GET/POST /api/compras` y `GET /api/compras/{id}`; la compra es atómica, aumenta el stock con un movimiento `entrada_compra` por artículo y no cambia el `precio_costo` del producto (issue #6).
- Inventario: tabla `movimientos_inventario` (migración `0003`) con CHECK de signo, origen y motivo, servicio de inventario que es el único que cambia el stock (bloqueo `FOR UPDATE` en orden de id, varios artículos por llamada), `POST /api/inventario/ajustes`, `GET /api/inventario/movimientos` y `stock_inicial` al crear una variante (issue #5).
- Catálogo: categorías, productos y variantes con migración `0002`, rutas de `api.md` sección 5, SKU normalizado, unicidad por índices, costo oculto al vendedor, filtros y paginación (issue #4).
- Usuarios, sesión y roles: tabla `usuarios` con migración Alembic, contraseñas Argon2, JWT HS256, `POST /api/auth/login`, `GET /api/auth/yo`, dependencia de rol, formato de error global y comando `python -m app.crear_usuario` (issue #3).
- Variables `JWT_SECRET` (obligatoria, mínimo 32 caracteres) y `JWT_EXPIRA_MINUTOS` (issue #3).
- Base del proyecto: API FastAPI con `GET /api/salud`, interfaz React y CI en GitHub Actions (issue #1).
- Specs iniciales: `architecture`, `business-rules`, `data-model`, `api` y `acceptance-criteria` en `specs/` (issue #2).
- `AGENTS.md`, roles de agentes en `.claude/agents/` y skill `flujo-percha` en `.claude/skills/` (issue #2).
- `docs/ai-log.md` y `docs/decisions.md` (issue #2).

### Changed

- `buscar_promocion` recibe las promociones vigentes ya cargadas y la categoría del producto (una consulta por venta, no por artículo); `exigir_categoria` de `services/productos.py` pasa a ser pública para que la use también M5; `DetalleVenta.promocion` se arma con las columnas congeladas y ya no inventa un nombre provisional (issue #8).
- Las ayudas de esquemas (`Entrada`, `Cambios`, `texto_obligatorio`, `texto_opcional`) y el filtro por días de Panamá (`condiciones_de_dias`) pasan a `schemas/comun.py` y `services/comun.py` para compartirlos entre módulos, sin cambiar el comportamiento de M2 ni M6 (issue #6).
- `specs/api.md`: se agrega el código `METODO_NO_PERMITIDO` (405) y se aclaran las reglas de login, 422 y recarga del usuario; `specs/business-rules.md` (RN-01, RN-03) menciona el comando de alta (issue #3).
- Reglas decididas por César: el descuento se limita al costo (RN-19), solo se devuelven prendas en buen estado (RN-16) y el vendedor ve todas las ventas sin costos (RN-02) (issue #21).
