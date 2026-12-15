# Modelo de datos

PostgreSQL 17, acceso con SQLAlchemy 2 y migraciones Alembic **[Propuesta]**. Las tablas `usuarios`, `productos`,
`variantes`, `proveedores`, `compras`, `ventas`, `detalle_venta`, `promociones` y `movimientos_inventario` vienen del
diagrama original; **[Propuesta]** se agregan `categorias`, `detalle_compra`, `devoluciones`, `detalle_devolucion` y
`alertas_stock`. Reglas en [`business-rules.md`](business-rules.md) (RN-xx).

## Convenciones

- Nombres de tablas y columnas en español, `snake_case`.
- `id`: `INTEGER GENERATED ALWAYS AS IDENTITY`, clave primaria. Las claves foráneas son `ON DELETE RESTRICT`: nada con historial se borra.
- Dinero: `NUMERIC(12,2)`. Porcentajes: `NUMERIC(5,2)` en porcentaje (`7.00` = 7 %). Nunca `float`.
- Fechas y horas: `TIMESTAMPTZ` en UTC; `DATE` solo en vigencia de promociones (se comparan en `America/Panama`).
- Textos de estado: `VARCHAR` con `CHECK ... IN (...)` (no tipos `ENUM`, para migrar más fácil).
- NN = `NOT NULL`.

## Diagrama entidad-relación

```mermaid
erDiagram
    usuarios ||--o{ ventas : registra
    usuarios ||--o{ compras : registra
    usuarios ||--o{ movimientos_inventario : realiza
    usuarios ||--o{ devoluciones : registra
    usuarios ||--o{ promociones : crea
    categorias ||--o{ productos : agrupa
    productos ||--o{ variantes : tiene
    proveedores ||--o{ compras : provee
    compras ||--|{ detalle_compra : contiene
    variantes ||--o{ detalle_compra : entra
    ventas ||--|{ detalle_venta : contiene
    variantes ||--o{ detalle_venta : sale
    ventas ||--o{ devoluciones : origina
    devoluciones ||--|{ detalle_devolucion : contiene
    detalle_venta ||--o{ detalle_devolucion : devuelve
    categorias |o--o{ promociones : aplica
    promociones |o--o{ detalle_venta : descuenta
    variantes ||--o{ movimientos_inventario : historial
    ventas |o--o{ movimientos_inventario : origina
    compras |o--o{ movimientos_inventario : origina
    devoluciones |o--o{ movimientos_inventario : origina
    variantes ||--o{ alertas_stock : genera
```

Respecto del ER de `PROYECTO.md` se añaden `usuarios-compras`, `usuarios-promociones` y las tres relaciones de
origen de `movimientos_inventario`, necesarias para RN-10, RN-17 y RN-20.

## Tablas

### usuarios (M1)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| nombre | VARCHAR(100) | NN | |
| email | VARCHAR(255) | NN | UNIQUE sobre `lower(email)` |
| password_hash | VARCHAR(255) | NN | hash Argon2, nunca texto plano (RN-01) |
| rol | VARCHAR(20) | NN | CHECK `rol IN ('administrador','vendedor')` |
| activo | BOOLEAN | NN | DEFAULT true |
| creado_en | TIMESTAMPTZ | NN | DEFAULT now() |

### categorias (M2)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| nombre | VARCHAR(80) | NN | UNIQUE sobre `lower(nombre)` |

### productos (M2)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| nombre | VARCHAR(150) | NN | |
| descripcion | TEXT | NULL | |
| categoria_id | INTEGER | NN | FK `categorias.id` |
| precio_costo | NUMERIC(12,2) | NN | CHECK `>= 0` |
| precio_venta | NUMERIC(12,2) | NN | CHECK `> 0` |
| activo | BOOLEAN | NN | DEFAULT true (RN-08) |
| creado_en, actualizado_en | TIMESTAMPTZ | NN | DEFAULT now() |

CHECK de tabla: `precio_venta >= precio_costo` (RN-06). Índice en `categoria_id`.

### variantes (M2)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| producto_id | INTEGER | NN | FK `productos.id` |
| sku | VARCHAR(40) | NN | UNIQUE (RN-04) |
| talla | VARCHAR(20) | NN | |
| color | VARCHAR(30) | NN | |
| stock | INTEGER | NN | DEFAULT 0, CHECK `>= 0` (RN-22) |
| stock_minimo | INTEGER | NN | DEFAULT 0, CHECK `>= 0` |
| creado_en | TIMESTAMPTZ | NN | DEFAULT now() |

UNIQUE índice sobre `(producto_id, lower(talla), lower(color))` (RN-05). `stock` es un valor derivado que solo
modifica el servicio de inventario; **invariante** (RN-20): `stock = SUM(movimientos_inventario.cantidad)`.
Consulta de verificación para pruebas: variantes donde `stock <> COALESCE(SUM(cantidad),0)` debe devolver 0 filas.

### proveedores (M3)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| nombre | VARCHAR(150) | NN | |
| contacto | VARCHAR(100) | NULL | |
| telefono | VARCHAR(30) | NULL | |
| email | VARCHAR(255) | NULL | |
| activo | BOOLEAN | NN | DEFAULT true |

El nombre no es único (decisión del issue #6).

### compras (M3)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| proveedor_id | INTEGER | NN | FK `proveedores.id` |
| usuario_id | INTEGER | NN | FK `usuarios.id` |
| fecha | TIMESTAMPTZ | NN | DEFAULT now() |
| numero_documento | VARCHAR(50) | NULL | |
| notas | TEXT | NULL | |
| total | NUMERIC(12,2) | NN | CHECK `>= 0`; = suma de `cantidad × costo_unitario` |

Índices en `proveedor_id` y `fecha` (issue #6). La suma del `total` no se expresa como `CHECK` (cruza tablas): la calcula el servicio al crear la compra, que no se edita. `numero_documento` no es único.

### detalle_compra (M3)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| compra_id | INTEGER | NN | FK `compras.id` |
| variante_id | INTEGER | NN | FK `variantes.id` |
| cantidad | INTEGER | NN | CHECK `> 0` |
| costo_unitario | NUMERIC(12,2) | NN | CHECK `>= 0` |

UNIQUE `(compra_id, variante_id)`. Índice en `variante_id` (issue #6).

### promociones (M5)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| nombre | VARCHAR(100) | NN | |
| descuento_pct | NUMERIC(5,2) | NN | CHECK `> 0 AND <= 100` |
| fecha_inicio | DATE | NN | inclusiva (RN-17) |
| fecha_fin | DATE | NN | inclusiva; CHECK `fecha_fin >= fecha_inicio` |
| categoria_id | INTEGER | NULL | FK `categorias.id`; NULL = todo el catálogo (temporada) |
| activa | BOOLEAN | NN | DEFAULT true |
| creado_por | INTEGER | NN | FK `usuarios.id` |
| creado_en | TIMESTAMPTZ | NN | DEFAULT now() |

Vigente: `activa AND fecha_inicio <= hoy AND hoy <= fecha_fin`, con "hoy" de `America/Panama` (función inyectable `app.reloj.hoy`). Índice `ix_promociones_fecha_inicio_fecha_fin` en `(fecha_inicio, fecha_fin)` (migración `0006`). Las claves foráneas `categoria_id` y `creado_por` son `ON DELETE RESTRICT`; las promociones no se borran (se desactivan) y una promoción usada por una venta no se puede borrar de la base. Los CHECK se llaman `descuento_pct_en_rango` y `fechas_en_orden`.

### ventas (M4)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| usuario_id | INTEGER | NN | FK `usuarios.id` |
| fecha | TIMESTAMPTZ | NN | DEFAULT now(); índice |
| subtotal | NUMERIC(12,2) | NN | CHECK `>= 0` |
| descuento_total | NUMERIC(12,2) | NN | CHECK `>= 0` |
| base_imponible | NUMERIC(12,2) | NN | CHECK `= subtotal - descuento_total` |
| itbms_pct | NUMERIC(5,2) | NN | CHECK `>= 0` (congelado, RN-13) |
| itbms | NUMERIC(12,2) | NN | CHECK `>= 0` |
| total | NUMERIC(12,2) | NN | CHECK `= base_imponible + itbms` |
| notas | TEXT | NULL | |

### detalle_venta (M4)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| venta_id | INTEGER | NN | FK `ventas.id` |
| variante_id | INTEGER | NN | FK `variantes.id`; índice |
| cantidad | INTEGER | NN | CHECK `> 0` |
| precio_unitario | NUMERIC(12,2) | NN | CHECK `>= 0`; congelado |
| costo_unitario | NUMERIC(12,2) | NN | CHECK `>= 0`; congelado |
| promocion_id | INTEGER | NULL | FK `promociones.id` ON DELETE RESTRICT (migración `0006`) |
| promocion_nombre | VARCHAR(100) | NULL | nombre de la promoción al vender, congelado (RN-13); CHECK: es nulo si y solo si `promocion_id` es nulo |
| descuento_pct | NUMERIC(5,2) | NN | DEFAULT 0, CHECK `BETWEEN 0 AND 100` (porcentaje de la promoción) |
| descuento_monto | NUMERIC(12,2) | NN | DEFAULT 0, CHECK `>= 0` (monto real tras el piso de costo) |
| descuento_limitado | BOOLEAN | NN | DEFAULT false (RN-19) |
| importe_bruto | NUMERIC(12,2) | NN | CHECK `= precio_unitario * cantidad` |
| importe_neto | NUMERIC(12,2) | NN | CHECK `= importe_bruto - descuento_monto` |

CHECK de tabla: `importe_neto >= costo_unitario * cantidad` (piso de costo, RN-19) y
`descuento_monto = 0 OR promocion_id IS NOT NULL` (sin descuento manual, RN-14). UNIQUE `(venta_id, variante_id)`. Índice en `variante_id` e índice en `ventas.fecha` (issue #7). Los CHECK de importes (`importe_bruto`, `importe_neto`, `base_imponible`, `total`) los calcula el servicio y los verifica la base; la migración `0005` los crea todos y deja `promocion_id` sin clave foránea; la `0006` (issue #8) agrega la clave, `promocion_nombre` y el CHECK `(promocion_id IS NULL) = (promocion_nombre IS NULL)`.

`promocion_nombre` existe porque editar o renombrar una promoción no debe alterar ventas pasadas (RN-13, CA-M4-05): si el nombre se leyera de `promociones`, una venta vieja mostraría "Camisetas 25 %" con el 10 % que realmente se aplicó. Por eso la venta guarda el id, el nombre y el `descuento_pct` de la promoción tal como estaban, y la respuesta de la API (`promocion`) los arma de esas columnas, nunca de la tabla `promociones`.

### devoluciones (M4, M6)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| venta_id | INTEGER | NN | FK `ventas.id` |
| usuario_id | INTEGER | NN | FK `usuarios.id` |
| fecha | TIMESTAMPTZ | NN | DEFAULT now() |
| motivo | TEXT | NN | CHECK `length(trim(motivo)) > 0` |
| monto_base | NUMERIC(12,2) | NN | CHECK `>= 0` |
| monto_itbms | NUMERIC(12,2) | NN | CHECK `>= 0` |
| monto_reembolso | NUMERIC(12,2) | NN | CHECK `= monto_base + monto_itbms` |

Índice `ix_devoluciones_venta_id` en `venta_id` (filtro del listado y suma de lo ya reembolsado; issue #9) e índice `ix_devoluciones_fecha` en `fecha` (los reportes filtran las devoluciones por rango de fechas, como `ventas.fecha`; migración `0008`, issue #10). Claves foráneas `venta_id` y `usuario_id` `ON DELETE RESTRICT`. Los CHECK se llaman `motivo_no_vacio` (el mismo texto que el de `movimientos_inventario`, no depende del idioma de la base), `monto_base_no_negativo`, `monto_itbms_no_negativo` y `reembolso_exacto`. Los montos los calcula el servicio (RN-15) y no se verifican contra la venta en la base (cruzan tablas). La longitud máxima del `motivo` (150) la valida la API; la base solo exige que no esté vacío.

### detalle_devolucion (M4, M6)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| devolucion_id | INTEGER | NN | FK `devoluciones.id` |
| detalle_venta_id | INTEGER | NN | FK `detalle_venta.id` |
| cantidad | INTEGER | NN | CHECK `> 0` |
| monto_base | NUMERIC(12,2) | NN | CHECK `>= 0` (RN-15) |

UNIQUE `(devolucion_id, detalle_venta_id)`; índice `ix_detalle_devolucion_detalle_venta_id` en `detalle_venta_id` (suma de lo ya devuelto y `cantidad_devuelta`). Claves foráneas `ON DELETE RESTRICT`; CHECK `cantidad_positiva` y `monto_base_no_negativo`. "No devolver más de lo vendido" (RN-15) no se expresa como `CHECK`: el servicio bloquea la fila de `ventas` (`FOR UPDATE`, decidido en el issue #9: así también se turna el ITBMS acumulado de toda la venta, no solo cada línea) y compara con la suma de `detalle_devolucion.cantidad` de la línea. `detalle_venta.cantidad_devuelta` no es una columna: se calcula con esa suma.

### movimientos_inventario (M6)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| variante_id | INTEGER | NN | FK `variantes.id` |
| usuario_id | INTEGER | NN | FK `usuarios.id` (usuario obligatorio) |
| fecha | TIMESTAMPTZ | NN | DEFAULT now() |
| tipo | VARCHAR(20) | NN | CHECK `IN ('inventario_inicial','entrada_compra','venta','devolucion','ajuste_dano','ajuste_extravio','ajuste_conteo')` |
| cantidad | INTEGER | NN | CHECK `<> 0`; con signo (lo garantiza el CHECK `signo_segun_tipo`: positivo en entradas y devoluciones, negativo en ventas, daños y extravíos, y distinto de 0 en el ajuste por conteo) |
| stock_resultante | INTEGER | NN | CHECK `>= 0` |
| motivo | TEXT | NN | CHECK `length(btrim(motivo, E' \t\n\r\f\x0B')) > 0` (motivo obligatorio: rechaza vacío y solo espacios, tabuladores o saltos de línea; no depende del idioma de la base) |
| venta_id | INTEGER | NULL | FK `ventas.id` |
| compra_id | INTEGER | NULL | FK `compras.id` |
| devolucion_id | INTEGER | NULL | FK `devoluciones.id` |

Las tres claves foráneas de origen se agregaron en la migración que crea cada tabla (#6 `compras`, #7 `ventas`, #9 `devoluciones`); antes eran columnas `INTEGER` sin FK, pero con el CHECK de origen ya activo. Las tres son `ON DELETE RESTRICT`: `compra_id` desde la migración `0004` (issue #6), `venta_id` desde la `0005` (issue #7) y `devolucion_id` desde la `0007` (issue #9). Al bajar esas migraciones los movimientos conservan su `compra_id`, `venta_id` o `devolucion_id` sin FK. El servicio recorta el `motivo` y limita su largo a 200 caracteres.

CHECK de signo: `tipo IN ('inventario_inicial','entrada_compra','devolucion') => cantidad > 0`;
`tipo IN ('venta','ajuste_dano','ajuste_extravio') => cantidad < 0`; `ajuste_conteo` cualquiera.

CHECK de origen (RN-20), exactamente uno según el tipo:

- `venta`: `venta_id` NN, `compra_id` y `devolucion_id` NULL.
- `entrada_compra`: `compra_id` NN, los otros NULL.
- `devolucion`: `devolucion_id` NN, los otros NULL.
- `inventario_inicial`, `ajuste_dano`, `ajuste_extravio`, `ajuste_conteo`: los tres NULL.

Índice `(variante_id, fecha)`. `fecha` es el inicio de la transacción (`now()`), así que el orden real de los movimientos es el de `id`. Inmutable en la práctica: la API no ofrece editar ni borrar (un *trigger* que lo imponga está diferido, ver `business-rules.md`).

### alertas_stock (M7)

| Columna | Tipo | Nulo | Restricciones |
|---|---|---|---|
| id | INTEGER | NN | PK |
| variante_id | INTEGER | NN | FK `variantes.id` |
| stock_al_emitir | INTEGER | NN | CHECK `>= 0` |
| stock_minimo | INTEGER | NN | CHECK `>= 0` (copia al emitir) |
| emitida_en | TIMESTAMPTZ | NN | DEFAULT now() |
| estado_envio | VARCHAR(10) | NN | DEFAULT 'pendiente', CHECK `IN ('pendiente','enviada','fallida')` |
| error_envio | TEXT | NULL | texto del fallo del webhook |
| enviada_en | TIMESTAMPTZ | NULL | |
| repuesta_en | TIMESTAMPTZ | NULL | NULL = alerta abierta |

UNIQUE parcial `uq_alertas_stock_variante_abierta` sobre `(variante_id) WHERE repuesta_en IS NULL`: como máximo una alerta abierta por variante, lo que
garantiza que **no se repita hasta reponer** (RN-23). Además, índice `ix_alertas_stock_variante_id`. Migración `0009` (issue #11).
`enviada_en` se llena solo con `estado_envio = 'enviada'`; `error_envio` solo con `'fallida'` (texto breve, máx. 200 caracteres, sin URL ni secretos). Una alerta `pendiente` es el envío en curso o que no terminó porque el proceso murió: sigue abierta y visible.

## Cobertura de reglas

| Necesidad | Dónde se garantiza |
|---|---|
| Origen de cada movimiento (RN-20) | `venta_id`, `compra_id`, `devolucion_id` y CHECK de origen en `movimientos_inventario` |
| Usuario y motivo obligatorios (RN-20) | `usuario_id` NN y `motivo` NN con CHECK no vacío |
| Stock = suma de movimientos, nunca negativo (RN-20, RN-22) | `variantes.stock` con CHECK `>= 0`, único servicio de inventario, consulta de verificación |
| Precio, costo, descuento e ITBMS congelados (RN-13) | `precio_unitario`, `costo_unitario`, `descuento_*`, `itbms_pct`, `itbms` en `detalle_venta` y `ventas` |
| Piso de costo (RN-19) | CHECK `importe_neto >= costo_unitario * cantidad` |
| Sin descuento manual (RN-14) | CHECK `descuento_monto = 0 OR promocion_id IS NOT NULL` |
| Promoción válida y nombre congelado (RN-13, RN-17) | CHECK de `promociones` (`descuento_pct`, fechas), FK `detalle_venta.promocion_id` RESTRICT y CHECK `(promocion_id IS NULL) = (promocion_nombre IS NULL)` |
| SKU único y combinación única (RN-04, RN-05) | UNIQUE en `variantes` |
| Alerta no repetida hasta reponer (RN-23) | UNIQUE parcial en `alertas_stock` |
| Devolución parcial y acumulada (RN-15) | `detalle_devolucion` ligado a `detalle_venta`, bloqueo y suma en el servicio |
| MCP sin acceso a usuarios (RN-25) | Rol `mcp_lector` **[Propuesta]** con `SELECT` solo en las tablas que leen las herramientas (`categorias`, `productos`, `variantes`, `ventas`, `detalle_venta`, `devoluciones`, `detalle_devolucion`), concedido tabla por tabla en `mcp_server/sql/crear_rol_mcp_lector.sql`; sin `usuarios` ni `INSERT/UPDATE/DELETE`. Una tabla nueva que una herramienta necesite requiere su propio `GRANT`; `alertas_stock` **no** se concede (el MCP no la usa) |
