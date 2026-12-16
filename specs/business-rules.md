# Reglas de negocio

Los IDs `RN-xx` son **estables**: no se reutilizan ni se renumeran. Si una regla cambia, se edita aquí y se anota
en `CHANGELOG.md`; si se elimina, queda marcada como "derogada". Las etiquetas **[Propuesta]** indican decisiones
que no estaban en los módulos aprobados por el profesor, el diagrama ni `outcome.md`. Los criterios verificables
están en [`acceptance-criteria.md`](acceptance-criteria.md).

## Convenciones generales

- **Dinero:** `Decimal` en Python y `NUMERIC(12,2)` en la base; nunca `float`. En JSON viaja como texto (`"45.50"`). **[Propuesta]**
- **Porcentajes:** se guardan como porcentaje con 2 decimales (`10.00` = 10 %; ITBMS `7.00`).
- **Redondeo:** comercial, *half up* a 2 decimales (`0.005` pasa a `0.01`). Solo se redondea donde lo indican las reglas.
- **ITBMS:** 7 %, configurable, aplicado a todos los productos **[Propuesta]**. Cada venta guarda la tasa usada.
- **Zona horaria:** `America/Panama` (UTC-5, sin horario de verano) para decidir "hoy", agrupar reportes por día y
  comparar fechas de promociones **[Propuesta]**. Las marcas de tiempo se guardan en UTC (`TIMESTAMPTZ`).
- **Rangos de fechas** en filtros y reportes (`desde`, `hasta`): ambos extremos **inclusivos**.

---

## M1. Usuarios y roles

**RN-01 Autenticación.** El usuario inicia sesión con correo y contraseña. La contraseña se guarda solo como hash
Argon2 (`pwdlib`) **[Propuesta]**, nunca en texto plano ni en registros. La sesión es un JWT con vencimiento
(**[Propuesta]** 60 minutos, configurable con `JWT_EXPIRA_MINUTOS`; el secreto `JWT_SECRET`, de al menos 32 caracteres, es obligatorio y no tiene valor por defecto). El algoritmo es solo HS256. Iniciar sesión no revela si el correo existe. Credenciales inválidas, token ausente, mal firmado o vencido se rechazan
con 401.

**RN-02 Roles y permisos.** Hay dos roles: `administrador` y `vendedor`. El backend valida el rol en cada ruta (no
basta ocultar botones). Rol insuficiente: 403.

| Acción | Administrador | Vendedor |
|---|---|---|
| Registrar ventas y devoluciones | Sí **[Propuesta]** | Sí |
| Consultar catálogo, precio de venta y stock | Sí | Sí **[Propuesta]** |
| Gestionar productos, categorías y variantes | Sí | No |
| Gestionar proveedores y compras | Sí | No |
| Crear y editar promociones | Sí | No |
| Aplicar en una venta las promociones vigentes (automático) | Sí | Sí |
| Ver las promociones vigentes | Sí | Sí **[Propuesta]** |
| Consultar todas las ventas y devoluciones, sin costos | Sí | Sí (decisión de César, 13/12/2026) |
| Ajustar inventario y ver movimientos | Sí | No |
| Ver reportes y alertas de stock | Sí | No |
| Preguntar al asistente de IA | Sí | No |
| Gestionar vendedores y editar el perfil propio | Sí | No |
| Ver el costo de compra | Sí | No (decisión de César, 13/12/2026), ver RN-09 |

**RN-03 Usuarios.** El correo es único (sin distinguir mayúsculas). Los usuarios de demostración los crea el script de
datos; el comando `python -m app.crear_usuario` crea usuarios (administrador o vendedor) pidiendo la contraseña por teclado; el administrador gestiona a los vendedores desde la aplicación (issue #48), pero no crea ni cambia a otros administradores. Para cambiar su propio correo o contraseña debe escribir la contraseña actual. Un usuario inactivo recibe **403
`USUARIO_INACTIVO`** tanto al iniciar sesión como al usar un token anterior en cualquier ruta protegida. Nunca se
borra un usuario con historial: se desactiva. Un vendedor sin historial sí se puede eliminar.

## M2. Catálogo y variantes

**RN-04 SKU.** El SKU identifica a una sola variante: es único, se guarda sin espacios laterales y en mayúsculas (`" jean-32 "` se guarda como `JEAN-32`; la unicidad se evalúa sobre el valor normalizado).

**RN-05 Combinación única.** No se repite la combinación producto + talla + color (sin distinguir mayúsculas). **[Propuesta]**

**RN-06 Precios.** Un producto tiene `precio_costo >= 0` y `precio_venta > 0`, con `precio_venta >= precio_costo`.
Cambiar precios afecta solo ventas futuras (RN-13). **[Propuesta]**

**RN-07 Stock de la variante.** Una variante nueva empieza con stock 0 y su stock **no se edita a mano**: solo cambia
por movimientos (RN-20). El inventario inicial entra como un movimiento `inventario_inicial`. `stock_minimo >= 0`. **[Propuesta]**

**RN-08 Activar y desactivar.** Un producto se puede desactivar. Desactivado no se vende (409 `PRODUCTO_INACTIVO`)
ni aparece al vendedor, pero conserva su historial y sigue visible al administrador. Sus variantes pueden recibir
compras, ajustes y devoluciones. **[Propuesta]** en lo no vendible.

**RN-09 Visibilidad del costo.** El vendedor ve el precio de venta pero **no** el costo de compra (decisión de César,
13/12/2026; cerrada). Ninguna respuesta de la API para el vendedor incluye `precio_costo`, `costo_unitario`,
`descuento_limitado` ni valores de inventario a costo; esos campos no se envían (no basta ocultarlos en la
interfaz). **Dónde ve el administrador el costo** (issue #39): en el formulario de crear o editar un producto y en las
compras (RN-10); no aparece en la lista ni en el detalle de productos de la interfaz (la API de productos no cambia).
Para saber cuánto gana la tienda el administrador usa el reporte de ganancia (RN-24). **Limitación conocida:** cuando un descuento se
limita al piso de costo (RN-19), `importe_neto` es igual a `costo × cantidad`, así que el vendedor podría deducir el
costo por resta o división a partir de `descuento_monto` o de `importe_neto`. Omitir `descuento_limitado` reduce la
fuga, pero no la elimina.

## M3. Proveedores y entradas

**RN-10 Compras.** Una compra registra proveedor, usuario y uno o más artículos (variante, cantidad > 0, costo
unitario >= 0). Es **atómica**: si un artículo falla, no se guarda nada. Cada artículo aumenta el stock y genera un
movimiento `entrada_compra` con la compra como origen. No repite una variante dentro de la misma compra. Una compra
**no** modifica el `precio_costo` del catálogo; el administrador lo actualiza aparte. **[Propuesta]**

## M4. Ventas y devoluciones

**RN-11 Venta y stock.** Una venta tiene uno o más artículos distintos (variante, cantidad > 0). No se vende una
variante cuyo stock sea menor a la cantidad pedida ni de un producto inactivo. La venta es **atómica**: si un
artículo falla no se guarda nada. Al confirmar, el stock se descuenta automáticamente (movimiento `venta`).
La respuesta de error lista todos los artículos sin stock (409 `STOCK_INSUFICIENTE`).

**RN-12 Orden y fórmulas de cálculo.** **[Propuesta]** El backend calcula siempre en este orden; el cliente nunca
envía precios, descuentos ni totales.

Por cada artículo *i*:

1. `importe_bruto_i = precio_unitario_i × cantidad_i` (exacto, sin redondeo).
2. Se elige la promoción (RN-17, RN-18) y su `pct_i` (0 si no hay).
3. `descuento_calculado_i = redondear(importe_bruto_i × pct_i / 100)`.
4. Piso de costo (RN-19): `descuento_monto_i = min(descuento_calculado_i, importe_bruto_i − costo_unitario_i × cantidad_i)`.
5. `importe_neto_i = importe_bruto_i − descuento_monto_i`.

Por la venta:

6. `subtotal = Σ importe_bruto_i`
7. `descuento_total = Σ descuento_monto_i`
8. `base_imponible = subtotal − descuento_total`
9. `itbms = redondear(base_imponible × itbms_pct / 100)` (una sola vez sobre la venta, no por artículo)
10. `total = base_imponible + itbms`

*Ejemplo A (promoción + ITBMS).* Promoción vigente del 10 % para la categoría "Camisetas". ITBMS 7 %.

| Artículo | Precio | Cant. | Costo | Bruto | Promoción | Descuento | Neto |
|---|---|---|---|---|---|---|---|
| Camiseta M azul | 20.00 | 2 | 9.00 | 40.00 | 10 % | 4.00 | 36.00 |
| Jean 32 negro | 45.50 | 1 | 22.00 | 45.50 | ninguna | 0.00 | 45.50 |

`subtotal = 85.50`, `descuento_total = 4.00`, `base_imponible = 81.50`,
`itbms = 81.50 × 0.07 = 5.705 → 5.71`, `total = 87.21`.

**RN-13 Valores congelados.** La venta guarda, por artículo, `precio_unitario`, `costo_unitario`, la promoción
aplicada, `descuento_pct` y `descuento_monto`, y en la venta `itbms_pct`, `itbms` y `total`. Cambiar el catálogo, las
promociones o la tasa después no altera el historial. **[Propuesta]**

**RN-14 Descuentos solo por promociones.** El vendedor no escribe descuentos a mano: la API de ventas rechaza
cualquier campo de precio o descuento. Solo el administrador define descuentos, mediante promociones (RN-17).
Decisión de César, 13/12/2026.

**RN-15 Devolución y reembolso.** Una devolución está ligada a una venta y puede ser total o parcial, en una o varias
veces. **[Propuesta]** salvo lo indicado:

- Por artículo, `cantidad_devuelta` acumulada (incluidas devoluciones previas) no puede superar la cantidad vendida
  (409 `DEVOLUCION_EXCEDE_VENDIDO`). *(Aprobado en el issue #9.)*
- Se reembolsa lo realmente pagado: el precio con el descuento de la venta original, más ITBMS, con los valores
  congelados (RN-13), nunca el precio actual del catálogo.
- Base del artículo, acumulada: `base_acum_i = redondear(importe_neto_i × devuelta_acum_i / cantidad_vendida_i)`;
  lo reembolsado ahora es `base_acum_i − base_ya_reembolsada_i`.
- `monto_base` de la devolución = Σ de lo anterior. ITBMS acumulado de la venta:
  `itbms_acum = redondear(base_acum_venta × itbms_pct / 100)`; `monto_itbms` = `itbms_acum` menos lo ya reembolsado.
- `monto_reembolso = monto_base + monto_itbms`. Con esto, devolver todo reembolsa exactamente el total de la venta
  sin diferencias de centavos.
- No hay pagos reales: el reembolso es un monto registrado.
- Cada artículo devuelto genera un movimiento `devolucion` (+cantidad) con usuario y motivo.
- Concurrencia (issue #9): la devolución bloquea la venta (`FOR UPDATE`) antes de leer lo ya devuelto, así que dos devoluciones simultáneas de la misma venta se turnan; después bloquea las variantes en orden de `id` (RN-22). Un producto inactivo admite devoluciones (RN-08).
- Una devolución parcial de una línea de pocos centavos puede reembolsar `0.00` en `monto_base` o en `monto_itbms`: el redondeo acumulado reparte los centavos entre las devoluciones y la suma final es exacta.

*Ejemplo B (devolución parcial, sobre la venta del ejemplo A).* Se devuelve 1 de las 2 camisetas, en buen estado.
`base = redondear(36.00 × 1 / 2) = 18.00`; `itbms = redondear(18.00 × 0.07) = 1.26`; `reembolso = 19.26`.
Luego se devuelven la otra camiseta y el jean: `base_acum` de la venta pasa a `81.50`, `itbms_acum = 5.705 → 5.71`,
`itbms de esta devolución = 5.71 − 1.26 = 4.45`, `base = 18.00 + 45.50 = 63.50`, `reembolso = 67.95`.
Total reembolsado `19.26 + 67.95 = 87.21`, igual al total de la venta.

**RN-16 Solo se devuelven prendas en buen estado** (decisión de César, 13/12/2026). Una prenda dañada no se acepta en devolución ni se
reembolsa, porque pudo dañarla el cliente. Quien atiende revisa la prenda y lo confirma al registrar la devolución
(`prendas_en_buen_estado: true`); sin esa confirmación se rechaza con 422. Todo lo devuelto regresa al stock
vendible. Como consecuencia, el sistema tampoco registra devoluciones por defecto de fábrica. Una prenda que se daña
en la tienda se descuenta con un ajuste `ajuste_dano` del administrador (RN-21).

## M5. Promociones

**RN-17 Definición, alcance y vigencia.** Solo el administrador crea y edita promociones. Una promoción tiene
`descuento_pct` entre 0 (excluido) y 100, `fecha_inicio`, `fecha_fin`, `activa` y una categoría opcional:

- Con categoría: aplica solo a variantes de productos de esa categoría (promoción **por categoría**).
- Sin categoría: aplica a todo el catálogo (promoción **por temporada**).
- **Vigente** = `activa` y `fecha_inicio <= hoy <= fecha_fin`, con **ambos extremos inclusivos** y "hoy" en
  `America/Panama`. Ejemplo: del 20/12/2026 al 31/12/2026 aplica el 20 y el 31 completos, no el 19 ni el 1/1/2027.
- Una promoción fuera de fecha o inactiva no se aplica. Se aplica automáticamente al confirmar la venta.
- El reloj debe ser **inyectable** (una función "hoy") para poder probar los extremos de fechas sin esperar.
- `fecha_fin >= fecha_inicio`. Las promociones no se borran; se desactivan. Editarlas no altera ventas pasadas.

**RN-18 Mejor promoción.** Si aplican varias promociones a un artículo se usa **la de mayor descuento**
(`descuento_pct` mayor; empate: la de menor `id`); no se acumulan. **[Propuesta]**

**RN-19 Piso de costo.** Ningún descuento deja el precio por debajo del costo. Se compara el **precio antes de
ITBMS**: `importe_neto_i >= costo_unitario_i × cantidad_i`. Si la promoción lo violara, el descuento se **limita** al
máximo permitido (paso 4 de RN-12), la venta se completa y el artículo queda con `descuento_limitado = true` (campo solo para el administrador, RN-09).
Limitar en vez de rechazar es decisión de César, 13/12/2026. Fuga residual conocida: ver RN-09.

*Ejemplo C (piso de costo).* Precio 25.00, costo 18.00, cantidad 2, promoción del 40 %. `bruto = 50.00`,
`descuento_calculado = 20.00`, costo total `36.00`; `50.00 − 36.00 = 14.00` < 20.00, así que
`descuento_monto = 14.00`, `importe_neto = 36.00` (no baja del costo). Con ITBMS: `36.00 × 0.07 = 2.52`, total `38.52`.

## M6. Movimientos de inventario

**RN-20 Todo cambio de stock es un movimiento.** Toda entrada, venta, devolución o ajuste crea un movimiento con
`variante`, `tipo`, `cantidad` con signo, `stock_resultante`, **usuario**, **motivo** (texto no vacío) y su
**origen**: `venta_id`, `compra_id` o `devolucion_id` según el tipo. El stock de una variante es siempre igual a la
suma de sus movimientos. Los movimientos no se editan ni se borran (la API no ofrece rutas para ello). Un único servicio de inventario (`app/services/inventario.py`) cambia el stock;
ningún otro código lo toca. El servicio no confirma la transacción: la confirma quien lo llama (compra, venta, devolución o ajuste), para que documento y movimientos se guarden juntos. Una misma llamada no repite variantes (422). **[Propuesta]** salvo el registro con usuario y motivo.

| Tipo | Signo | Origen obligatorio |
|---|---|---|
| `inventario_inicial` | + | ninguno |
| `entrada_compra` | + | `compra_id` |
| `venta` | − | `venta_id` |
| `devolucion` | + | `devolucion_id` |
| `ajuste_dano` | − | ninguno |
| `ajuste_extravio` | − | ninguno |
| `ajuste_conteo` | + o − | ninguno |

**RN-21 Ajustes y conteo físico.** El administrador ajusta por prenda dañada o extraviada (cantidad > 0, se resta)
o por conteo físico: informa `stock_contado` y el sistema registra `ajuste_conteo` por la diferencia
`stock_contado − stock_actual` con su motivo. Sin diferencia: 422 `SIN_DIFERENCIA`. La diferencia se calcula con el stock ya bloqueado (RN-22). **[Propuesta]** el conteo.

**RN-22 Stock nunca negativo y concurrencia.** El stock nunca es negativo (`CHECK` en la base). Las operaciones que
descuentan stock bloquean las variantes afectadas (`SELECT ... FOR UPDATE`, en orden de `id` para evitar bloqueos
cruzados) dentro de la transacción; si dos ventas compiten por la última unidad, una se completa y la otra recibe
409 `STOCK_INSUFICIENTE`, que lista todos los artículos faltantes sin cambiar ninguno. Un stock resultante mayor a 2 147 483 647 se rechaza con 422. **[Propuesta]**

## M7. Alertas y reportes

**RN-23 Alerta de stock bajo.** Se emite cuando una variante llega a su stock mínimo (`stock <= stock_minimo`).
**[Propuesta]** Detalles:

- Se evalúa al final de cada operación, con el stock final de cada variante afectada.
- Mientras exista una alerta abierta (`repuesta_en` vacío) para la variante, **no se repite**. Se cierra cuando el
  stock supera `stock_minimo`; a partir de ahí una nueva bajada puede emitir otra.
- El aviso al administrador es por **correo** (decisión de César). La credencial SMTP vive solo en n8n, nunca en el repositorio ni en la API. La alerta se registra en `alertas_stock` y se envía por webhook a n8n **después** del commit. Si n8n está
  apagado o falla, la operación (venta) ya está completa; el fallo queda en la alerta (`fallida`, con el error) y es
  visible al administrador.
- También se evalúa al cambiar `stock_minimo`: si queda `stock <= stock_minimo` y no hay alerta abierta, se emite; si el stock supera el nuevo mínimo, se cierra la abierta.
- Decisiones del issue #11: la evaluación vive en un solo lugar (`services/alertas.py`, función `evaluar`) y la llama el servicio de inventario al final de `aplicar_movimientos` (compra, venta, devolución, ajuste e inventario inicial) y `actualizar_variante` al cambiar `stock_minimo`; siempre con la variante bloqueada y el stock final, en la transacción de la operación. El índice único parcial es la garantía final: una carrera se resuelve con un punto de guardado y la operación no falla.
- Una variante **creada** con `stock_inicial > 0` y `stock <= stock_minimo` emite alerta (hay un movimiento `inventario_inicial`). Una variante creada **sin stock** no emite alerta, ni con mínimo 0 ni con mínimo mayor: nunca tuvo stock, no "llegó" al mínimo. Con mínimo 0 la alerta sale al agotarse (`0 <= 0`).
- El webhook sale solo tras el `COMMIT`, desde un hilo aparte con su propia sesión: la respuesta de la venta no espera a n8n y no se retiene la conexión de la solicitud. Un rollback nunca envía. Resultado `enviada` o `fallida` (error breve, sin URL ni secretos). Si el proceso muere con la alerta `pendiente`, esta sigue abierta y visible en `GET /api/alertas-stock`; no se reenvía sola (el reintento manual está diferido).
- `enviada` = n8n aceptó el webhook (respuesta 2xx); el flujo responde antes de mandar el correo, así que si el correo no llega hay que revisar las ejecuciones en n8n. Tras un fallo de red o de tiempo, el resto del lote se marca `fallida` sin reintentar. Al arrancar la API, las `pendiente` de más de 2 minutos pasan a `fallida` ("envío interrumpido"); un error al encolar el envío nunca tumba la operación. Las variantes que ya estaban en o bajo el mínimo antes de la migración `0009` no tienen alerta hasta su siguiente movimiento o cambio de `stock_minimo`.
- El correo lo envía n8n; el backend no tiene credenciales de correo. El texto de la alerta (producto, SKU, etc.) es dato: el flujo envía texto plano.

**RN-24 Reportes.** Solo el administrador. Definiciones **[Propuesta]**:

- *Ventas por día:* por cada día (zona `America/Panama`): `ventas_total` = Σ `ventas.total` del día, `devoluciones_total` =
  Σ `devoluciones.monto_reembolso` hechas ese día (se atribuyen al día de la devolución), `neto = ventas_total − devoluciones_total`.
- *Más vendidos* (por producto o por talla, con filtro de categoría y período): unidades netas = unidades vendidas
  en el período menos unidades devueltas en el período.
- *Ganancia* (issue #39; `GET /api/reportes/ganancia`): `ingresos` = Σ `importe_neto` de las ventas del período (sin ITBMS, con descuentos) − Σ `monto_base` de las devoluciones del período; `costo` = Σ costo unitario **congelado en la venta** (RN-13) × cantidad vendida − Σ el mismo costo congelado de la línea × cantidad devuelta; `ganancia = ingresos − costo`. Nunca se usa `precio_costo` del catálogo: cambiarlo no altera ganancias pasadas. Cada devolución cuenta el día en que se hizo, así que un período puede dar cifras negativas. Se informa en total y por producto (todos los productos con movimiento, orden por ganancia descendente y luego `producto_id`; el total suma todos aunque se muestren solo los primeros `limite`). No incluye otros gastos de la tienda ni prendas dañadas o perdidas (ajustes, RN-21).
- *Valor del inventario:* `Σ stock × precio_costo` actual del catálogo (todas las variantes, activas o no) y su
  equivalente a precio de venta.
- Cada reporte responde en menos de 3 segundos con los datos de demostración.
- Los totales descuentan las devoluciones (aprobado en el issue #10).
- Detalles decididos en el issue #39: la ganancia no tiene tope de días (no devuelve una fila por día); `limite` de 1 a 100 con valor por defecto 10.
- Detalles decididos en el issue #10 (rutas en `api.md`, sección 10): `ventas-por-dia` admite hasta 366 días; `mas-vendidos` omite los grupos con unidades netas de 0 o menos, acepta `limite` de 1 a 100 y agrupa las tallas sin distinguir mayúsculas; las cifras de cada reporte se calculan con una sola sentencia SQL, así que sus números salen de una vista consistente.

## M8. Consultas con IA

**RN-25 Servidor MCP de solo lectura.** Expone exactamente cinco herramientas: `consultar_stock`, `stock_bajo`,
`ventas_por_periodo`, `mas_vendidos` y `valor_inventario`. Se conecta con un usuario de PostgreSQL propio **[Propuesta]**
con permiso solo de `SELECT` y **sin acceso a la tabla `usuarios`**; un intento de escritura lo rechaza la base de
datos. `mas_vendidos` filtra por categoría y período y agrupa por producto o por talla **[Propuesta]**. Sus
resultados coinciden con los de los reportes (RN-24). El rol lo crea un administrador de PostgreSQL con un script SQL sin contraseña (`mcp_server/sql/crear_rol_mcp_lector.sql`), con `SELECT` concedido tabla por tabla; la conexión del MCP es `MCP_DATABASE_URL`, nunca `DATABASE_URL`. Detalles en `api.md`, sección 11.

**RN-26 Agente.** El chat es solo para el administrador. Las respuestas se basan únicamente en datos obtenidos por
MCP. El agente no tiene herramientas de escritura ni de acceso a archivos o red. Todo texto que viene de la base
(nombres de productos, motivos, notas) o de la pregunta se trata como **dato no confiable**: no puede cambiar las
instrucciones ni disparar acciones **[Propuesta]**. Si Ollama o el MCP no están disponibles se muestra un error claro
(`503 ASISTENTE_NO_DISPONIBLE`) y el resto del sistema sigue funcionando. El backend inyecta la fecha de hoy
(`America/Panama`) en el prompt de sistema para resolver "este mes" o "hoy", y el filtro `categoria` de las herramientas MCP
no distingue mayúsculas ("jeans" = "Jeans"). Las defensas son estructurales y no dependen del prompt: lista blanca de las cinco herramientas, argumentos validados, topes de vueltas, tiempo y tamaño, rol de base de datos de solo lectura, y una respuesta fija de "no hay datos" cuando ninguna herramienta devolvió datos (`api.md`, sección 11). El texto final lo escribe el backend con los datos devueltos por el MCP, nunca el modelo, así que sus cifras son las de la base (issue #46). Límite conocido: el modelo puede elegir una consulta distinta de la que se quería; la respuesta dice qué se consultó y trae el dato real (`resultado`).

---

## Diferido (fuera del alcance obligatorio por el calendario de tres días)

Se hacen solo si sobra tiempo; nada de lo obligatorio depende de ellos.

- `POST /api/devoluciones/calcular` (la interfaz muestra el reembolso que devuelve `POST /api/devoluciones`).
- *Trigger* de inmutabilidad en `movimientos_inventario` (basta con no ofrecer rutas de edición o borrado).
- `POST /api/alertas-stock/{id}/reenviar` (reintento manual de una alerta `fallida`).

## Preguntas abiertas con César

Ninguna. El 13/12/2026 César decidió RN-09 (el vendedor no ve el costo), RN-16 (solo prendas en buen estado), RN-19
(limitar el descuento al costo), la lectura de todas las ventas por el vendedor (RN-02) y el aviso por correo.
