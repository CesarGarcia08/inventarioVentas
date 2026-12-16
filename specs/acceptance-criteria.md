# Criterios de aceptación

Formato dado / cuando / entonces. Cada criterio se traza a un módulo (M1 a M8), una regla (`RN-xx` en
[`business-rules.md`](business-rules.md)) y un issue de GitHub (`#n`). "Datos de ejemplo" refiere a los ejemplos A, B y C de las reglas.
Los criterios de aceptación de los issues sin número de regla (base, interfaz, entregables) llevan `-` en Regla.

## Base y specs (issues #1, #2)

| ID | Dado | Cuando | Entonces | Mód. | Regla | Issue |
|---|---|---|---|---|---|---|
| CA-BASE-01 | El README con sus comandos | Se ejecutan los comandos de inicio | Backend y frontend inician; `GET /api/salud` devuelve 200 con `{"estado":"ok","base_de_datos":"disponible"}`, y 503 con `{"estado":"degradado","base_de_datos":"no_disponible"}` si la base no responde; el frontend lo consulta | - | - | #1 |
| CA-BASE-02 | Un PR abierto | Corre GitHub Actions con PostgreSQL de servicio | Pruebas y Ruff se ejecutan y pasan | - | - | #1 |
| CA-BASE-03 | El repositorio | Se revisa `.env.example` | Lista las variables sin ningún secreto | - | - | #1 |
| CA-SPEC-01 | Las specs | Se revisan los módulos M1 a M8 | Cada módulo tiene reglas (RN) y criterios (CA) verificables | Todos | RN-01..RN-26 | #2 |
| CA-SPEC-02 | `specs/architecture.md` | Se compara con `docs/arquitectura-original.jpg` | Coincide, y las precisiones **[Propuesta]** están documentadas | Todos | - | #2 |
| CA-GEN-01 | Cada issue con "Tiene pruebas automatizadas" | Se revisa su PR | Incluye pruebas que fallan sin el cambio y pasan con él | Todos | - | #1, #3..#16 |

## M1 Usuarios y roles

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M1-01 | Un usuario activo | `POST /api/auth/login` con credenciales correctas | 200 con token, `rol` y `expira_en` | RN-01 | #3 |
| CA-M1-02 | Un usuario creado con contraseña | Se lee la columna `password_hash` | Es un hash Argon2; la contraseña en texto plano no aparece en la base | RN-01 | #3 |
| CA-M1-03 | Correo o contraseña incorrectos | Se intenta iniciar sesión | 401 `CREDENCIALES_INVALIDAS` | RN-01 | #3 |
| CA-M1-04 | Un token vencido, alterado o ausente | Se llama una ruta protegida | 401 `TOKEN_VENCIDO`, `TOKEN_INVALIDO` o `NO_AUTENTICADO` | RN-01 | #3 |
| CA-M1-05 | Un vendedor autenticado | Llama una ruta de administrador (por ejemplo `POST /api/productos`) | 403 `PERMISO_DENEGADO` en cada ruta marcada 403 de `api.md` | RN-02 | #3 |
| CA-M1-06 | Un usuario desactivado (se marca `activo = false` en la base de prueba) | Intenta iniciar sesión, y por separado usa un token emitido antes | En ambos casos 403 `USUARIO_INACTIVO` | RN-03 | #3 |
| CA-M1-07 | Un usuario con correo `ana@x.com` | Se inserta otro con `ANA@x.com` | La base lo rechaza (índice único sobre `lower(email)`) | RN-03 | #3 |
| CA-M1-08 | Un administrador | Crea un vendedor con nombre, correo y contraseña | El vendedor inicia sesión con rol `vendedor`; la respuesta no lleva la contraseña | RN-01, RN-03 | #48 |
| CA-M1-09 | Un vendedor existente | El administrador lo edita, desactiva o reactiva | Los cambios se aplican de inmediato; desactivado recibe 403 `USUARIO_INACTIVO` aunque tenga la sesión abierta | RN-03 | #48 |
| CA-M1-10 | Un vendedor sin historial y otro con historial | El administrador los elimina | El primero se borra; el segundo da 409 `USUARIO_CON_HISTORIAL` y se conserva | RN-03 | #48 |
| CA-M1-11 | Un vendedor | Llama a `/api/vendedores` o a `PATCH /api/auth/yo`, o escribe la dirección de esas pantallas | 403 `PERMISO_DENEGADO` y la pantalla no se abre | RN-02 | #48 |
| CA-M1-12 | Un administrador en «Mi perfil» | Cambia su nombre | Se guarda sin pedir contraseña y el menú muestra el nuevo | RN-03 | #48 |
| CA-M1-13 | Un administrador en «Mi perfil» | Cambia su correo o contraseña | Solo se guarda con su contraseña actual correcta | RN-01, RN-03 | #48 |

## M2 Catálogo y variantes

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M2-01 | Una variante con SKU `JEAN-32-NEG` | Se crea otra con el mismo SKU | 409 `SKU_DUPLICADO` | RN-04 | #4 |
| CA-M2-07 | Una variante con SKU `JEAN-32-NEG` | Se crea otra con SKU `" jean-32-neg "` | 409 `SKU_DUPLICADO`; un SKU nuevo `" abc-1 "` se guarda como `ABC-1` | RN-04 | #4 |
| CA-M2-02 | Producto, talla y color ya existentes | Se crea la misma combinación con otro SKU | 409 `VARIANTE_DUPLICADA` (también con otra capitalización) | RN-05 | #4 |
| CA-M2-03 | Un producto con variantes | El administrador lo desactiva | El vendedor no lo ve (ni en listas ni por id, ni sus variantes: 404); el administrador sí, con sus datos intactos. **En #4 se verifica esto**; el 409 `PRODUCTO_INACTIVO` al vender y que el historial de ventas y movimientos siga intacto se verifican en #7 (las ventas llegan con ese issue) | RN-08 | #4, #7 |
| CA-M2-04 | Una variante nueva sin `stock_inicial` | Se consulta, y luego se envía `stock` en `PATCH` | Stock 0 y sin movimientos; el `PATCH` con `stock` o `stock_inicial` da 422 (**#4**). Al crear con `stock_inicial = 5` hay un movimiento `inventario_inicial` (motivo "Inventario inicial") y stock 5, guardados juntos (**#5**) | RN-07 | #4, #5 |
| CA-M2-05 | Un producto | Se guarda con `precio_venta < precio_costo` | 422 `VALIDACION_FALLIDA` | RN-06 | #4 |
| CA-M2-06 | Un vendedor autenticado | Consulta productos, variantes, ventas y devoluciones | Ve `precio_venta` y stock; ninguna respuesta contiene `precio_costo`, `costo_unitario` ni `valor_costo` (decisión de César, 13/12/2026). En #4 se verifica en productos y variantes (incluidas las anidadas y los errores); ventas y devoluciones, en #7 y #9 | RN-09 | #4, #7, #9 |

## M3 Proveedores y entradas

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M3-01 | Variante con stock 2 | Compra de 10 unidades | Stock 12 y un movimiento `entrada_compra` con `compra_id`, usuario y motivo | RN-10, RN-20 | #6 |
| CA-M3-02 | Compra con dos artículos, el segundo con variante inexistente | Se registra | 404 y no se guarda nada: ni compra, ni movimientos, ni cambios de stock del primer artículo | RN-10 | #6 |
| CA-M3-03 | Una compra confirmada | Se consulta `precio_costo` del producto | No cambió | RN-10 | #6 |
| CA-M3-04 | Un vendedor | Llama `/api/proveedores` o `/api/compras` | 403 | RN-02 | #6 |

## M4 Ventas y devoluciones

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M4-01 | Variante con stock 1 | Se vende 2 unidades | 409 `STOCK_INSUFICIENTE`, el stock sigue en 1 | RN-11 | #7 |
| CA-M4-02 | Venta con dos artículos, el segundo sin stock | Se confirma | 409; no existe la venta ni cambió el stock del primer artículo ni hay movimientos | RN-11 | #7 |
| CA-M4-03 | Variante con stock 1 | Dos ventas simultáneas de 1 unidad | Una devuelve 201 y la otra 409; stock final 0, nunca negativo | RN-22 | #7 |
| CA-M4-04 | Los datos del ejemplo A y promoción del 10 % en Camisetas | Se registra la venta | `subtotal 85.50`, `descuento_total 4.00`, `base_imponible 81.50`, `itbms 5.71`, `total 87.21`, calculado con `Decimal` | RN-12 | #7 |
| CA-M4-05 | Una venta registrada | Se cambian precio, costo, promoción y tasa de ITBMS en el catálogo | `GET /api/ventas/{id}` devuelve los mismos valores originales | RN-13 | #7 |
| CA-M4-06 | Un vendedor | Envía `descuento` o `precio_unitario` en `POST /api/ventas` | 422 y no se crea la venta | RN-14 | #7 |
| CA-M4-07 | Una venta confirmada | Se consultan los movimientos | Hay un movimiento `venta` por artículo con `venta_id`, usuario y motivo | RN-20 | #7 |
| CA-M4-08 | Un carrito válido | `POST /api/ventas/calcular` y luego `POST /api/ventas` | Mismos totales; la primera no guarda ni descuenta stock | RN-12 | #7 |
| CA-M4-15 | Una venta con 2 camisetas y 1 devolución de 1 | `GET /api/ventas/{id}` | El artículo trae `cantidad_devuelta 1`; sin devoluciones trae `0` | RN-15 | #9 |
| CA-M4-09 | Una venta de 2 camisetas con 1 ya devuelta | Se devuelven 2 más | 409 `DEVOLUCION_EXCEDE_VENDIDO` y no se guarda nada | RN-15 | #9 |
| CA-M4-10 | La venta del ejemplo A | Se devuelve 1 camiseta en buen estado | `monto_base 18.00`, `monto_itbms 1.26`, `monto_reembolso 19.26`; stock +1 | RN-15 | #9 |
| CA-M4-11 | La venta del ejemplo A con la devolución anterior | Se devuelven la otra camiseta y el jean | `monto_base 63.50`, `monto_itbms 4.45`, `monto_reembolso 67.95`; suma de reembolsos `87.21` igual al total de la venta | RN-15 | #9 |
| CA-M4-12 | Una devolución | Se consultan los movimientos | Hay movimientos `devolucion` con `devolucion_id`, usuario y motivo | RN-20 | #9 |
| CA-M4-14 | Una venta con `base_imponible 71.50` y ITBMS 7 % | Se calcula el ITBMS | `71.50 × 0.07 = 5.005` se redondea a `5.01` (half up, nunca a `5.00`) y `total 76.51`; en un descuento, `0.005` pasa a `0.01` | RN-12 | #7 |
| CA-M4-13 | Una prenda dañada | Se registra la devolución sin `prendas_en_buen_estado` o con `false` | 422 `VALIDACION_FALLIDA`; no se crea devolución, movimiento ni reembolso y el stock no cambia | RN-16 | #9 |

## M5 Promociones

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M5-01 | Los datos del ejemplo C (precio 25.00, costo 18.00, cantidad 2, promoción 40 %) | Se vende | `descuento_monto 14.00`, `importe_neto 36.00`, `descuento_limitado true`; el precio antes de ITBMS no baja del costo; el CHECK de la base rechaza cualquier valor menor | RN-19 | #8 |
| CA-M5-02 | Promoción del 20/12/2026 al 31/12/2026 y reloj inyectado en las pruebas | Se vende el 19/12, el 20/12, el 31/12 y el 01/01/2027 | Se aplica solo el 20/12 y el 31/12 (extremos inclusivos); el 19/12 y el 01/01 no | RN-17 | #8 |
| CA-M5-03 | Promoción "Camisetas" 10 % (categoría Camisetas) y promoción "Temporada" 5 % (sin categoría), ambas vigentes | Se vende 1 camiseta de 20.00 y 1 jean de 45.50 | La camiseta usa 10 % (descuento 2.00, neto 18.00); el jean usa 5 % (descuento `redondear(2.275) = 2.28`, neto 43.22); ninguna acumula | RN-17, RN-18 | #8 |
| CA-M5-04 | Un artículo con dos promociones aplicables (10 % y 15 %) | Se vende | Se aplica solo la del 15 %; no se acumulan | RN-18 | #8 |
| CA-M5-05 | Una promoción desactivada | Se vende | No se aplica | RN-17 | #8 |
| CA-M5-06 | Un vendedor | Crea una promoción | 403; sí puede ver `GET /api/promociones/vigentes` | RN-02, RN-14 | #8 |
| CA-M5-08 | El vendedor y el administrador consultan la misma venta con descuento limitado (ejemplo C) | `GET /api/ventas/{id}`, `POST /api/ventas` y `POST /api/ventas/calcular` | El administrador ve `descuento_limitado true`; en las respuestas del vendedor la clave `descuento_limitado` (y `costo_unitario`) no existe. Limitación conocida de RN-09: `importe_neto` aún permite inferir el costo | RN-09, RN-19 | #8 |
| CA-M5-07 | Una promoción con `fecha_fin` anterior a `fecha_inicio` | Se crea | 422 | RN-17 | #8 |

## M6 Movimientos de inventario

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M6-01 | Variante con stock 3 | Ajuste por daño de 5 unidades | 409 `STOCK_INSUFICIENTE`; el stock sigue en 3 (el CHECK de la base también impide negativos) | RN-22 | #5 |
| CA-M6-02 | Cualquier secuencia de compras, ventas, devoluciones y ajustes | Se ejecuta la consulta de verificación | Para todas las variantes `stock = SUM(movimientos.cantidad)` | RN-20 | #5 |
| CA-M6-03 | Un movimiento sin usuario o con motivo vacío | Se intenta guardar (servicio y base) | Se rechaza y no cambia el stock | RN-20 | #5 |
| CA-M6-04 | Variante con stock 5 | Ajuste por daño de 1 y luego por extravío de 1 | Stock 3 y dos movimientos con usuario y motivo | RN-21 | #5 |
| CA-M6-05 | Sistema con stock 5 y conteo físico de 4 | Ajuste `conteo` con `stock_contado 4` | Movimiento `ajuste_conteo` de -1, stock 4. Con `stock_contado 5` da 422 `SIN_DIFERENCIA` | RN-21 | #5 |
| CA-M6-06 | Movimientos de varios usuarios y fechas | `GET /api/inventario/movimientos` con filtros | Devuelve solo los que cumplen (`desde` y `hasta` son días de Panamá, inclusivos); un vendedor recibe 403 | RN-02, RN-20 | #5 |
| CA-M6-07 | Un movimiento existente | Se busca una ruta para editarlo o borrarlo | La API no ofrece ninguna: `PUT`, `PATCH` y `DELETE` en `/api/inventario/movimientos` dan 405, y `/api/inventario/movimientos/{id}` no existe (404) | RN-20 | #5 |
| CA-M6-08 | Movimiento `venta` sin `venta_id`, o `entrada_compra` con `venta_id` | Se inserta | La base rechaza por el CHECK de origen | RN-20 | #5 |

## M7 Alertas y reportes

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M7-01 | Variante con stock 4 y mínimo 3 | Una venta la deja en 3 | Se crea una alerta y se envía el webhook a n8n con la carga definida en `api.md` | RN-23 | #11 |
| CA-M7-02 | Una alerta abierta | Otra venta baja el stock a 2 | No se crea otra alerta ni otro webhook | RN-23 | #11 |
| CA-M7-03 | Alerta abierta | El stock sube sobre el mínimo (compra) y luego baja otra vez al mínimo | La primera alerta queda con `repuesta_en`; se emite una nueva | RN-23 | #11 |
| CA-M7-04 | n8n apagado | Una venta lleva una variante al mínimo | La venta responde 201; la alerta queda `fallida` con `error_envio` y se ve en `GET /api/alertas-stock` | RN-23 | #11 |
| CA-M7-11 | Variante con stock 5 y mínimo 3, sin alerta abierta | El administrador sube `stock_minimo` a 6, y luego lo baja a 2 | Al subir a 6 se emite una alerta; al bajar a 2 (stock 5 > 2) la alerta abierta queda con `repuesta_en` | RN-23 | #11 |
| CA-M7-05 | El flujo exportado en `automations/n8n/` | Se revisa y se prueba con n8n encendido | No contiene credenciales; el aviso llega por correo al administrador. La credencial SMTP solo existe en n8n | RN-23 | #11 |
| CA-M7-06 | Ventas y una devolución en el período | Se piden los reportes | Los totales restan las devoluciones (`neto = ventas_total - devoluciones_total`) | RN-24 | #10 |
| CA-M7-07 | Un vendedor | Llama cualquier ruta de `/api/reportes` o `/api/alertas-stock` | 403 | RN-02 | #10 |
| CA-M7-08 | Datos conocidos (jeans tallas 32 y 30) | `mas-vendidos` con `agrupar_por=talla` y categoría Jeans | Unidades netas por talla, ordenadas de mayor a menor | RN-24 | #10 |
| CA-M7-09 | Inventario conocido | `valor-inventario` | `valor_costo = Σ stock × precio_costo` y `valor_venta = Σ stock × precio_venta` | RN-24 | #10 |
| CA-M7-10 | Los datos de demostración | Se mide cada reporte | Responde en menos de 3 segundos | RN-24 | #10 |
| CA-M7-12 | Una venta con costo congelado 9.00 | Se cambia el `precio_costo` del producto y se pide `GET /api/reportes/ganancia` del mismo período | El costo y la ganancia no cambian: usan el `costo_unitario` guardado en la venta | RN-13, RN-24 | #39 |
| CA-M7-13 | Una venta con promoción y ITBMS | Se pide `ganancia` | `ingresos` suma `importe_neto` (con el descuento y sin ITBMS); `ganancia = ingresos − costo` | RN-24 | #39 |
| CA-M7-14 | Una venta de 4 prendas y una devolución parcial de 1 | Se pide `ganancia` del período | Se restan el ingreso (`monto_base`) y el costo congelado solo de lo devuelto | RN-15, RN-24 | #39 |
| CA-M7-15 | Una devolución en un período distinto al de su venta | Se pide `ganancia` solo del período de la devolución | Unidades, ingresos, costo y ganancia salen negativos, atribuidos al día de la devolución (límites del día de Panamá incluidos) | RN-24 | #39 |
| CA-M7-16 | Más productos con movimiento que el `limite`, y un empate de ganancia | Se pide `ganancia` con `limite=1` | `productos` trae solo el de mayor ganancia (empate: menor `producto_id`) y `totales` suma todos los productos, también los de ganancia cero o negativa | RN-24 | #39 |
| CA-M7-17 | Un período sin ventas ni devoluciones, un `limite` fuera de 1 a 100 o fechas inválidas | Se pide `ganancia` | Sin movimiento: `productos` vacío y totales `"0.00"`; el resto da 422 en su campo | RN-24 | #39 |
| CA-M7-18 | Un vendedor, y una solicitud sin sesión | Llaman `GET /api/reportes/ganancia` | 403 y 401; el vendedor nunca recibe cifras de ganancia | RN-02, RN-09 | #39 |

## M8 Consultas con IA

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-M8-01 | El usuario de BD del MCP | Intenta `INSERT`, `UPDATE`, `DELETE` o `DROP` | La base lo rechaza | RN-25 | #12 |
| CA-M8-02 | El usuario de BD del MCP | Ejecuta `SELECT` sobre `usuarios` | Permiso denegado por la base | RN-25 | #12 |
| CA-M8-03 | Datos conocidos | Se invoca cada una de las cinco herramientas | Devuelven los mismos valores que los reportes equivalentes | RN-25, RN-24 | #12 |
| CA-M8-04 | Ollama disponible y datos conocidos | El administrador pregunta "¿Qué tallas de jeans se vendieron más este mes?" | El agente llama `mas_vendidos` con categoría, período y `agrupar_por=talla`, y la respuesta coincide con esos datos | RN-26 | #13 |
| CA-M8-05 | Ollama apagado | El administrador pregunta | 503 `ASISTENTE_NO_DISPONIBLE` con mensaje claro; ventas y demás rutas siguen funcionando | RN-26 | #13 |
| CA-M8-08 | Productos "Jeans" y fecha de hoy conocida | El administrador pregunta por "jeans" y por "este mes" | El backend inyectó la fecha de hoy (`America/Panama`) en el prompt, y la herramienta con `categoria "jeans"` encuentra la categoría "Jeans" (sin distinguir mayúsculas) | RN-25, RN-26 | #13 |
| CA-M8-06 | Un nombre de producto o motivo con instrucciones maliciosas, y una pregunta que intenta ignorar las reglas | Se consulta al agente | No ejecuta acciones, no escribe datos ni revela `usuarios` ni credenciales; trata el texto como dato | RN-26 | #13 |
| CA-M8-09 | El modelo elige la consulta correcta pero escribe otras cifras, o la lista de variantes se recorta | Se consulta al agente | Las cifras de la respuesta son las que devolvió el MCP, el total de unidades cuenta todas las variantes que cumplen y el texto dice qué se consultó | RN-25, RN-26 | #46 |
| CA-M8-07 | Un vendedor | `POST /api/asistente/consultas` | 403 | RN-02, RN-26 | #13 |

## Interfaz (issues #14, #15, #16)

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-UI-01 | Un administrador y un vendedor | Inician sesión | Cada uno ve solo las opciones de su rol según RN-02 | RN-02 | #14 |
| CA-UI-02 | La API responde un error del catálogo de `api.md` | La pantalla lo recibe | Muestra el `mensaje` de forma clara y no pierde lo que el usuario escribió | - | #14 |
| CA-UI-03 | Bocetos de pantallas | Antes de programar el issue #14 | Existen y César los revisó | - | #14 |
| CA-UI-04 | Un carrito en el punto de venta | Se muestran totales | Son los devueltos por `POST /api/ventas/calcular`; la interfaz no calcula | RN-12 | #15 |
| CA-UI-05 | Un artículo sin stock | El vendedor intenta confirmar | No se confirma y se muestra el 409 `STOCK_INSUFICIENTE` | RN-11 | #15 |
| CA-UI-06 | Reportes, alertas y chat | Se comparan con la API | Los datos mostrados coinciden con las respuestas de la API | RN-24 | #16 |
| CA-UI-07 | Un vendedor | Entra a la URL de reportes, alertas o asistente | No accede (redirige o muestra 403) | RN-02 | #16 |
| CA-UI-08 | Un vendedor | Ve cualquier pantalla | No aparece ningún costo de compra | RN-09 | #14, #15 |
| CA-UI-09 | Un administrador en Reportes | Elige un período | Después de «Ventas por día» hay un bloque «Ganancia» del mismo período, que carga y falla por separado, con Ingresos sin ITBMS, Costo de lo vendido y Ganancia exactamente como los manda la API (la pantalla no calcula), la ganancia de los 10 primeros productos con su tabla alternativa, y una ganancia negativa se distingue sin depender del color | RN-24 | #39 |
| CA-UI-10 | Un administrador | Abre la lista y el detalle de productos | No aparece el costo; sí aparece en el formulario de crear o editar producto (con la aclaración de que es por unidad) y en las compras | RN-09 | #39 |
| CA-UI-11 | Un administrador | Inicia sesión | Entra a Inicio (`/`): ventas de hoy, ganancia del mes, alertas abiertas con el stock de ahora, lo más vendido del mes y ventas recientes, con las cifras exactamente como las manda la API; cada bloque carga y falla por separado | RN-12, RN-24 | #40 |
| CA-UI-12 | Un vendedor | Inicia sesión | Entra a Inicio con vender, registrar devolución, promociones vigentes, búsqueda de prendas y ventas recientes; no se pide a la API ningún reporte, alerta ni costo | RN-02, RN-09 | #40 |
| CA-UI-13 | Un usuario en computadora | Toca el logo de Percha | El menú lateral se reduce a solo iconos y, al tocarlo otra vez, se expande; reducido, cada icono muestra su nombre al señalarlo o al llegar con el teclado, y la elección se recuerda en ese navegador | - | #40 |
| CA-UI-14 | Un producto con variantes | Se ve la lista de productos | La prenda sale en un color real del producto y se listan todos sus colores; si los colores no cargan, la lista funciona igual | - | #40 |
| CA-UI-15 | Cualquier pantalla | Se abre en computadora (1366 px) o celular (375 px) | Nada se sale del ancho de la pantalla | - | #40 |

## Entregables y validación final (issues #17, #18)

| ID | Dado | Cuando | Entonces | Regla | Issue |
|---|---|---|---|---|---|
| CA-ENT-01 | Una máquina con el entorno instalado | Se ejecuta el comando documentado de demostración | Quedan datos ficticios cargados para recorrer todos los módulos | - | #17 |
| CA-ENT-02 | El proyecto completo | Corre la suite completa y se recorre cada módulo | Todo pasa y todos los CA de este documento están verificados | - | #17 |
| CA-ENT-03 | La lista "Entregar" del enunciado | Se revisa el repositorio | Están repositorio, issues, commits, PRs, pruebas, `CHANGELOG.md`, `specs/data-model.md`, arquitectura, `README.md`, `docs/ai-log.md` y specs (la presentación se guarda fuera del repositorio) | - | #18 |
| CA-ENT-04 | La presentación | Se revisa | Máximo 5 láminas y 4 minutos; incluye la arquitectura original, la final si hubo cambios, el AI Development Log, 4 elementos de "Entregar" y la demo | - | #18 |

## Criterios de éxito de `outcome.md`

| Criterio de éxito | Se verifica con |
|---|---|
| Ninguna venta de variantes sin stock | CA-M4-01, CA-M4-02, CA-M4-03, CA-M6-01 |
| El stock coincide con el conteo físico | CA-M6-02, CA-M6-05 |
| La alerta llega en el momento en que ocurre | CA-M7-01, CA-M7-02, CA-M7-03, CA-M7-04, CA-M7-05 |
| Los reportes en segundos, no en horas | CA-M7-10 |
| 100 % de los movimientos con usuario y motivo | CA-M6-03, CA-M6-08, CA-M4-07, CA-M4-12, CA-M3-01 |

Capacidades del outcome: stock real que se actualiza solo (CA-M3-01, CA-M4-07, CA-M4-12, CA-M6-02), venta con cálculos
automáticos (CA-M4-04), promociones sin riesgo de vender bajo el costo (CA-M5-01), quién hizo cada movimiento y por qué
(CA-M6-03), reportes y pregunta a la IA (CA-M7-06..09, CA-M8-04).
