# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Unreleased]

### Fixed

- El backend arranca en Windows aunque el Control de aplicaciones bloquee los archivos compilados de SQLAlchemy: se instala el paquete oficial en Python puro, misma versión (issue #28).

### Added

- Rediseño visual de la interfaz (issue #14), propuesto con la skill Impeccable y aprobado por César: inicio de sesión con un perchero animado (lienzo con prendas que se deslizan y reaccionan al mouse, etiqueta con cordón, impulso al enviar; quieto con "reducir movimiento", en pausa con la pestaña oculta y con el formulario funcionando aunque el lienzo falle), menú lateral de mezclilla oscura con iconos, tokens de color mostaza e índigo, pestañas, chips, avisos, tablas que pasan a tarjetas en celular, dibujos SVG de prendas por categoría teñidos con el color de la variante, y en el detalle de producto una matriz talla por color con el stock (con texto para "Stock bajo" y "Agotado"). La tipografía Archivo se sirve desde `frontend/src/fuentes/` con el texto completo de su licencia (SIL Open Font License 1.1); no hay dependencia de fuentes. En celular el menú es un botón "Menú" que se abre y se cierra (también con Escape). Nueva compra guarda un borrador por usuario en `sessionStorage` si la sesión vence al guardar, y un límite de errores muestra un mensaje con botón para recargar si una pantalla falla.
- Correcciones del issue #14: el nombre del usuario en Movimientos filtra por esa persona (sin campo de número), el menú muestra solo lo que existe, filtros sincronizados con la URL, foco en el primer error, aviso de página fuera de rango, 403 `USUARIO_INACTIVO` cierra la sesión, un 401 tardío no cierra la sesión nueva, el stock se refresca tras un 409 en ajustes y aviso si la lista de variantes se corta a 1000.
- Interfaz en React (issue #14): inicio de sesión por rol, catálogo (productos, variantes y categorías), proveedores, compras, ajustes de inventario y movimientos, con estados de carga, vacío y error, filtros y paginación de la API, formularios accesibles y vista para celular. El vendedor solo ve el catálogo, sin costos, también si escribe la dirección de otra sección. Cliente de API único, token en `sessionStorage` validado con `GET /api/auth/yo`, tipografía Archivo servida localmente, y pruebas con Vitest y Playwright (API simulada, escritorio y celular). Dependencias nuevas: `react-router-dom` y, solo para desarrollo, `@testing-library/user-event`. Boceto en `docs/bocetos/issue-14.html`.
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

- La página de inicio pasa a ser el inicio de sesión, que conserva el aviso de que la API o la base de datos no responden; Playwright acepta `PERCHA_PUERTO_WEB` y `PERCHA_PUERTO_API` y las pruebas de navegador ya no leen la base real (issue #14).
- `buscar_promocion` recibe las promociones vigentes ya cargadas y la categoría del producto (una consulta por venta, no por artículo); `exigir_categoria` de `services/productos.py` pasa a ser pública para que la use también M5; `DetalleVenta.promocion` se arma con las columnas congeladas y ya no inventa un nombre provisional (issue #8).
- Las ayudas de esquemas (`Entrada`, `Cambios`, `texto_obligatorio`, `texto_opcional`) y el filtro por días de Panamá (`condiciones_de_dias`) pasan a `schemas/comun.py` y `services/comun.py` para compartirlos entre módulos, sin cambiar el comportamiento de M2 ni M6 (issue #6).
- `specs/api.md`: se agrega el código `METODO_NO_PERMITIDO` (405) y se aclaran las reglas de login, 422 y recarga del usuario; `specs/business-rules.md` (RN-01, RN-03) menciona el comando de alta (issue #3).
- Reglas decididas por César: el descuento se limita al costo (RN-19), solo se devuelven prendas en buen estado (RN-16) y el vendedor ve todas las ventas sin costos (RN-02) (issue #21).
