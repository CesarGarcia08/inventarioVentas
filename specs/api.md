# API REST de Percha

Contrato para backend y para el frontend, que puede construir pantallas con datos simulados siguiendo los ejemplos.
Reglas en [`business-rules.md`](business-rules.md) (RN-xx); modelo en [`data-model.md`](data-model.md).

## 1. Convenciones

- Base: `/api`. JSON UTF-8. Rutas, campos y códigos de error en español. En la demo: `http://localhost:8000/api` (puerto definido en el README).
- Autenticación: `Authorization: Bearer <token>` (JWT de `POST /api/auth/login`). Roles: `administrador` (ADM) y `vendedor` (VEN).
- **Dinero** como texto con 2 decimales (`"45.50"`); **porcentajes** como texto (`"10.00"`). Fechas `YYYY-MM-DD`; marcas de tiempo ISO 8601 con zona (`2026-12-14T15:30:00-05:00`). Rangos `desde`/`hasta` inclusivos.
- Paginación en listados: `?pagina=1&tamano=20` (máx. 100). Respuesta: `{"items": [...], "total": 57, "pagina": 1, "tamano": 20}`.
- **Campos solo para ADM**: `precio_costo`, `costo_unitario`, `valor_costo` y `descuento_limitado`. Para el vendedor **no se envían** en ninguna respuesta (la clave no existe, RN-09). Limitación conocida: ver RN-09.
- Los cuerpos de entrada rechazan campos desconocidos (422). En particular, la venta no acepta precios ni descuentos (RN-14).

### Formato de error

```json
{"error": {"codigo": "STOCK_INSUFICIENTE", "mensaje": "No hay stock suficiente.", "detalle": [{"variante_id": 12, "sku": "CAM-M-AZU", "solicitado": 3, "disponible": 1}]}}
```

`mensaje` es legible para el usuario; `detalle` puede ser `null`. Los errores de validación (422) nunca repiten el valor enviado (puede ser una contraseña): solo el nombre del campo y el problema. Los 401 llevan el encabezado `WWW-Authenticate: Bearer`.

| HTTP | Código | Cuándo |
|---|---|---|
| 401 | `NO_AUTENTICADO` | Falta el token |
| 401 | `TOKEN_INVALIDO` | Token mal formado, firma o algoritmo incorrectos, o el usuario del token ya no existe |
| 401 | `TOKEN_VENCIDO` | Token vencido |
| 401 | `CREDENCIALES_INVALIDAS` | Correo o contraseña incorrectos |
| 403 | `PERMISO_DENEGADO` | El rol no puede usar la ruta |
| 403 | `USUARIO_INACTIVO` | Usuario desactivado (al iniciar sesión o al usar un token anterior) |
| 404 | `NO_ENCONTRADO` | El recurso no existe (`detalle` indica cuál; en una ruta inexistente es `null`) |
| 405 | `METODO_NO_PERMITIDO` | El método HTTP no existe para esa ruta (la respuesta incluye `Allow`) |
| 409 | `STOCK_INSUFICIENTE` | Falta stock (venta, ajuste) |
| 409 | `PRODUCTO_INACTIVO` | Venta de producto inactivo |
| 409 | `SKU_DUPLICADO`, `VARIANTE_DUPLICADA`, `NOMBRE_DUPLICADO` | Violación de unicidad |
| 409 | `EMAIL_DUPLICADO` | Ya hay un usuario con ese correo; `detalle: {"campo": "email"}` |
| 409 | `USUARIO_CON_HISTORIAL` | Se intentó eliminar a un vendedor que ya registró operaciones |
| 409 | `DEVOLUCION_EXCEDE_VENDIDO` | Más unidades de las vendidas, contando devoluciones anteriores (RN-15); `detalle` lista `{detalle_venta_id, vendido, ya_devuelto, solicitado}` |
| 422 | `VALIDACION_FALLIDA` | Cuerpo o parámetros inválidos; `detalle` lista `{campo, problema}` (incluye motivo vacío, campos prohibidos como `stock` o `descuento`, `precio_venta < precio_costo`, fechas de promoción invertidas, artículo repetido) |
| 422 | `SIN_DIFERENCIA` | Conteo físico igual al stock (RN-21) |
| 503 | `ASISTENTE_NO_DISPONIBLE` | Ollama o MCP apagados (RN-26) |
| 504 | `ASISTENTE_TIEMPO_AGOTADO` | El asistente no respondió a tiempo |
| 500 | `ERROR_INTERNO` | Error inesperado, sin detalles internos |

## 2. Resumen de rutas

| Módulo | Método y ruta | ADM | VEN |
|---|---|---|---|
| Salud | `GET /api/salud` | público | público |
| M1 | `POST /api/auth/login` | público | público |
| M1 | `GET /api/auth/yo` | Sí | Sí |
| M1 | `PATCH /api/auth/yo` (perfil propio) | Sí | 403 |
| M1 | `GET, POST /api/vendedores`; `GET, PATCH, DELETE /api/vendedores/{id}` | Sí | 403 |
| M2 | `GET /api/categorias` | Sí | Sí |
| M2 | `POST /api/categorias`; `PATCH /api/categorias/{id}` | Sí | 403 |
| M2 | `GET /api/productos`; `GET /api/productos/{id}` | Sí | Sí (solo activos, sin costo) |
| M2 | `POST /api/productos`; `PATCH /api/productos/{id}`; `POST /api/productos/{id}/variantes` | Sí | 403 |
| M2 | `GET /api/variantes`; `GET /api/variantes/{id}` | Sí | Sí (solo activos, sin costo) |
| M2 | `PATCH /api/variantes/{id}` | Sí | 403 |
| M3 | `GET, POST /api/proveedores`; `PATCH /api/proveedores/{id}` | Sí | 403 |
| M3 | `GET, POST /api/compras`; `GET /api/compras/{id}` | Sí | 403 |
| M4 | `POST /api/ventas/calcular`; `POST /api/ventas`; `GET /api/ventas`; `GET /api/ventas/{id}` | Sí | Sí (sin costos) |
| M4 | `POST /api/devoluciones`; `GET /api/devoluciones`; `GET /api/devoluciones/{id}` | Sí | Sí (sin costos) |
| M5 | `GET /api/promociones/vigentes` | Sí | Sí |
| M5 | `GET, POST /api/promociones`; `PATCH /api/promociones/{id}` | Sí | 403 |
| M6 | `GET /api/inventario/movimientos`; `POST /api/inventario/ajustes` | Sí | 403 |
| M7 | `GET /api/reportes/ventas-por-dia`, `/ganancia`, `/mas-vendidos`, `/valor-inventario` | Sí | 403 |
| M7 | `GET /api/alertas-stock` | Sí | 403 |
| M8 | `POST /api/asistente/consultas` | Sí | 403 |

Todas las rutas protegidas devuelven 401 sin token válido y 403 si el rol no alcanza.

## 3. Salud

### GET /api/salud

Solo comprueba que el backend y su base de datos responden. Sin autenticación (definido en el issue #1).

- `200`: `{"estado": "ok", "base_de_datos": "disponible"}`
- `503`: `{"estado": "degradado", "base_de_datos": "no_disponible"}`

Es la única ruta que no usa el formato de error de la sección 1.

## 4. M1 Usuarios y sesión

### POST /api/auth/login

Pública. Solicitud: `{"email": "admin@percha.test", "password": "..."}`

`200`:
```json
{"access_token": "eyJ...", "token_type": "bearer", "expira_en": 3600,
 "usuario": {"id": 1, "nombre": "Ana Pérez", "email": "admin@percha.test", "rol": "administrador"}}
```
El correo se compara sin distinguir mayúsculas y sin espacios laterales; la contraseña tiene entre 1 y 256 caracteres y no se recorta. El cuerpo rechaza campos desconocidos. `USUARIO_INACTIVO` solo se devuelve si la contraseña es correcta; con contraseña incorrecta siempre es `CREDENCIALES_INVALIDAS`, igual que con un correo inexistente.

Errores: 401 `CREDENCIALES_INVALIDAS`, 403 `USUARIO_INACTIVO` (también en cualquier ruta protegida con un token de un usuario desactivado), 422.

### GET /api/auth/yo
Devuelve el usuario del token: `{"id": 1, "nombre": "Ana Pérez", "email": "...", "rol": "administrador"}`.

Cada solicitud protegida recarga al usuario de la base: desactivarlo o cambiarle el rol se aplica de inmediato, sin esperar a que venza el token.

Los usuarios se crean con el comando `python -m app.crear_usuario` (pide la contraseña por teclado; ver README) y, para la demostración, con el script de datos; los vendedores se gestionan además desde la aplicación (abajo). Un administrador solo se crea con el comando.

### PATCH /api/auth/yo
Solo el administrador cambia su propio perfil: `{nombre?, email?, password_nueva?, password_actual?}`, con al menos un campo -> `200` con el mismo objeto que `GET /api/auth/yo`. Cambiar el correo o la contraseña exige `password_actual`; si falta o no es correcta, 422 en ese campo (no 401, que significaría sesión vencida) y no se guarda nada. `rol` y `activo` no se aceptan (422). 409 `EMAIL_DUPLICADO`. Cambiar la contraseña no cierra otras sesiones abiertas: duran hasta que venza su token.

### /api/vendedores (solo administrador)
Objeto: `{"id": 2, "nombre": "Luis Mora", "email": "luis@percha.test", "activo": true, "creado_en": "2026-12-14T15:30:00-05:00"}`. Nunca lleva la contraseña ni su hash.

- `GET /api/vendedores?activo=&pagina=&tamano=` -> página ordenada por nombre. `GET /api/vendedores/{id}` -> el objeto.
- `POST /api/vendedores` `{nombre, email, password}` -> `201`. El rol siempre es `vendedor`; enviar `rol` da 422.
- `PATCH /api/vendedores/{id}` `{nombre?, email?, password?, activo?}` -> `200`. Desactivarlo corta también su sesión abierta. Cambiar la contraseña no cierra una sesión abierta: dura hasta que venza su token.
- `DELETE /api/vendedores/{id}` -> `204` solo si no tiene historial; si lo tiene, 409 `USUARIO_CON_HISTORIAL`.
- Nombre de 1 a 100 caracteres; correo de hasta 255, con `@` y sin espacios, guardado en minúsculas; contraseña de 8 a 256, sin recortar. 409 `EMAIL_DUPLICADO`.
- El id de un administrador responde 404: aquí no se ve ni se cambia a ningún administrador.

## 5. M2 Catálogo y variantes

**Reglas comunes de M2**

- **Dinero de entrada:** solo como **texto** con hasta 2 decimales y hasta 10 dígitos enteros (`"45.50"`, `"45"`; se guarda y se devuelve `"45.00"`). Se rechazan con 422 los números JSON (`45.5`), los booleanos, `null`, `NaN`, `Infinity`, signos, exponentes, más de 2 decimales y lo que no cabe en `NUMERIC(12,2)`. Así nunca se pierde precisión con `float`.
- **Textos:** se recortan los espacios laterales; vacío tras recortar, más largo que el límite del modelo de datos (o la `descripcion`, máx. 2000) o con carácter nulo (`\u0000`) o sustituto suelto: 422. Lo mismo vale para `q` en la URL. El SKU, además, se guarda en mayúsculas (RN-04).
- **Enteros** (`stock_minimo`, ids en el cuerpo): solo enteros JSON entre 0 (ids: 1) y 2 147 483 647; `5.0`, `"5"` y `true` dan 422.
- **Ids en la ruta** (`/{id}`): uno que no es un número da 422; uno numérico que no existe, o fuera del rango de INTEGER, da 404 `NO_ENCONTRADO` con `detalle: {"recurso": "producto", "id": 999}`. Ids en la URL como filtro (`categoria_id`, `producto_id`) fuera de rango: 422.
- **PATCH:** solo cambia lo enviado. Un `null` en un campo obligatorio da 422; solo `descripcion: null` borra el texto (una descripción en blanco también). Un cuerpo vacío `{}` da 422 (no hay nada que cambiar). Las reglas entre campos se validan sobre el resultado final (un valor nuevo junto con el guardado). Campos desconocidos: 422.
- **Listados:** `pagina` desde 1 (máx. 1 000 000) y `tamano` de 1 a 100 (defecto 20); fuera de rango: 422. Una página sin resultados devuelve `items: []` con el `total` real. El orden es estable (producto: nombre e id; variante: SKU e id). `q` no distingue mayúsculas, recorta espacios (en blanco = sin filtro, máx. 150 caracteres) y toma `%`, `_` y `\` como letras normales.
- **Unicidad:** la garantiza la base con índices únicos, sin distinguir mayúsculas, también en Ñ y vocales con acento (la base no debe usar el idioma `C`; ver README); si dos solicitudes compiten, la perdedora recibe el mismo 409 (nunca 500). Si chocan a la vez el SKU y la combinación talla + color, el error es `SKU_DUPLICADO`.

### Categorías
- `GET /api/categorias` (ADM, VEN) -> `[{"id": 3, "nombre": "Jeans"}]`, sin paginar, ordenado por nombre sin distinguir mayúsculas.
- `POST /api/categorias` `{"nombre": "Jeans"}` -> `201` (ADM). Nombre de 1 a 80 caracteres. 409 `NOMBRE_DUPLICADO` (sin distinguir mayúsculas).
- `PATCH /api/categorias/{id}` `{"nombre"}` (ADM) -> `200` con la categoría. 404 si no existe; 409 `NOMBRE_DUPLICADO` (cambiar solo las mayúsculas del propio nombre es válido).

### Productos
Objeto (ADM; el vendedor no recibe `precio_costo` ni productos inactivos):
```json
{"id": 5, "nombre": "Jean slim", "descripcion": null, "categoria": {"id": 3, "nombre": "Jeans"},
 "precio_venta": "45.50", "precio_costo": "22.00", "activo": true}
```
La interfaz del administrador ya no muestra `precio_costo` en la lista ni en el detalle (solo en el formulario de crear o editar y en las compras; la ganancia se ve en los reportes, RN-24); la API de productos no cambia. La respuesta del vendedor se arma con un esquema que no tiene `precio_costo` (la clave no existe, tampoco en las variantes anidadas); no se quita después. No hay filtros ni orden por costo.
- `GET /api/productos?q=&categoria_id=&activo=&pagina=&tamano=` -> paginado. `q` busca en el nombre. `activo` solo lo respeta ADM; **el vendedor solo ve activos** y `activo` se ignora.
- `GET /api/productos/{id}` -> producto con `"variantes": [ ...objeto variante... ]` (por id). Para el vendedor, un producto inactivo da 404, igual que uno inexistente.
- `POST /api/productos` (ADM) `{nombre, descripcion?, categoria_id, precio_costo, precio_venta}` -> `201`. `nombre` 1 a 150; `precio_costo >= 0`; `precio_venta > 0`. 422 `VALIDACION_FALLIDA` con `detalle: [{"campo": "precio_venta", "problema": "..."}]` si `precio_venta < precio_costo`. **`categoria_id` que no existe: 404** `NO_ENCONTRADO` con `detalle: {"recurso": "categoria", "id": n}` (igual que el proveedor o la variante inexistentes de una compra); fuera del rango de INTEGER: 422.
- `PATCH /api/productos/{id}` (ADM) cualquiera de los campos (`nombre`, `descripcion`, `categoria_id`, `precio_costo`, `precio_venta`) y `activo`. No altera ventas pasadas. Actualiza `actualizado_en`. Misma regla de precios y de `categoria_id` que al crear.

### Variantes
Objeto:
```json
{"id": 31, "sku": "JEAN-32-NEG", "producto": {"id": 5, "nombre": "Jean slim", "activo": true},
 "categoria": {"id": 3, "nombre": "Jeans"}, "talla": "32", "color": "negro",
 "stock": 8, "stock_minimo": 3, "precio_venta": "45.50", "precio_costo": "22.00"}
```
(`precio_costo` solo ADM; el precio sale del producto.)
- `GET /api/variantes?q=&producto_id=&categoria_id=&con_stock=&stock_bajo=&pagina=&tamano=` -> paginado. `q` busca por SKU o nombre de producto (sin distinguir mayúsculas). `con_stock=true`: `stock > 0`; `con_stock=false`: `stock = 0`. `stock_bajo=true` (`stock <= stock_minimo`) solo ADM; `stock_bajo=false` (`stock > stock_minimo`) también. **El vendedor que envíe `stock_bajo`, con cualquier valor, recibe 403** `PERMISO_DENEGADO`. El vendedor no ve las variantes de productos inactivos.
- `GET /api/variantes/{id}`. Para el vendedor, la variante de un producto inactivo da 404, igual que una inexistente.
- `POST /api/productos/{id}/variantes` (ADM) `{sku, talla, color, stock_minimo?: 0, stock_inicial?: 0}` -> `201`. `sku` 1 a 40 caracteres (único, RN-04), `talla` 1 a 20, `color` 1 a 30, `stock_minimo >= 0`. 409 `SKU_DUPLICADO` / `VARIANTE_DUPLICADA` (producto + talla + color sin distinguir mayúsculas, RN-05). 404 si el producto no existe (un producto inactivo sí admite variantes).
  `stock_inicial` es un entero entre 0 y 2 147 483 647 (como `stock_minimo`). Si es `> 0`, la variante y su movimiento `inventario_inicial` (motivo "Inventario inicial", usuario que la crea) se guardan en la misma transacción; si algo falla, no queda ninguno de los dos. Con 0 o sin enviarlo no se crea movimiento (RN-07, RN-20). No existe un campo `stock` y `PATCH` tampoco acepta `stock_inicial`.
- `PATCH /api/variantes/{id}` (ADM) `{sku?, talla?, color?, stock_minimo?}`. Enviar `stock` -> 422 (RN-07). Mismos 409 que al crear. Cambiar `stock_minimo` re-evalúa la alerta (RN-23) solo si el valor cambió: con la variante bloqueada, abre una alerta si queda `stock <= stock_minimo` y no hay una abierta, o cierra la abierta si el stock supera el nuevo mínimo.

## 6. M3 Proveedores y compras (solo ADM)

- `GET /api/proveedores?activo=&pagina=&tamano=`; `POST /api/proveedores` `{nombre, contacto?, telefono?, email?}` -> `201`; `PATCH /api/proveedores/{id}` (incluye `activo`).
 Objeto: `{"id": 2, "nombre": "Textiles del Istmo", "contacto": null, "telefono": null, "email": null, "activo": true}`
 Reglas (decididas en el issue #6, la spec no las fijaba): el listado es paginado (convención de la sección 1), ordenado por nombre sin distinguir mayúsculas y luego por id; `nombre` de 1 a 150 caracteres, `contacto` hasta 100, `telefono` hasta 30 y `email` hasta 255 (el correo no se valida más allá del largo). Los textos se recortan y no admiten carácter nulo ni sustitutos sueltos (como en M2); un dato opcional en blanco se guarda como `null`. El nombre **no** es único. El `POST` no acepta `activo` (nace activo). En el `PATCH` (mismas reglas que en M2: solo cambia lo enviado, `{}` y campos desconocidos dan 422) un `null` en `contacto`, `telefono` o `email` borra el dato; en `nombre` y `activo` da 422. Un proveedor inexistente da 404 `NO_ENCONTRADO` (`detalle: {"recurso": "proveedor", "id": n}`). No hay `DELETE` ni `GET /api/proveedores/{id}`.
- `POST /api/compras`:
```json
{"proveedor_id": 2, "numero_documento": "F-0091", "notas": null,
 "articulos": [{"variante_id": 31, "cantidad": 10, "costo_unitario": "22.00"}]}
```
`201`:
```json
{"id": 14, "proveedor": {"id": 2, "nombre": "Textiles del Istmo"}, "usuario": {"id": 1, "nombre": "Ana Pérez"},
 "fecha": "2026-12-14T09:10:00-05:00", "numero_documento": "F-0091", "notas": null, "total": "220.00",
 "articulos": [{"variante_id": 31, "sku": "JEAN-32-NEG", "cantidad": 10, "costo_unitario": "22.00"}]}
```
Genera un movimiento `entrada_compra` por artículo (RN-10). Atómica. Errores: 404 `NO_ENCONTRADO` (proveedor o variante), 422 (`cantidad <= 0`, variante repetida).
- `GET /api/compras?proveedor_id=&desde=&hasta=&pagina=&tamano=` (paginado) y `GET /api/compras/{id}`.

Reglas de las compras (decididas en el issue #6, la spec no las fijaba):

- **Cuerpo:** `proveedor_id` e ids de variante son enteros JSON de 1 a 2 147 483 647; `cantidad`, entero de 1 a 2 147 483 647; `costo_unitario`, dinero como **texto** con hasta 2 decimales y 10 dígitos enteros, `>= 0` (el 0 es válido); `numero_documento` hasta 50 caracteres y `notas` hasta 2000, ambos opcionales, recortados, sin carácter nulo y `null` si quedan en blanco; `articulos` lleva de 1 a 200 artículos (el tope evita una consulta y un bloqueo enormes). Campos desconocidos, también dentro de un artículo (como `total` o `subtotal`): 422. El `total` lo calcula el servidor y nunca se recibe.
- **422 (`VALIDACION_FALLIDA`)** además de los casos de arriba: variante repetida (campo `articulos`), un `total` que no cabe en `NUMERIC(12,2)` (campo `articulos`) o un stock resultante mayor a 2 147 483 647. El rol se revisa antes que el cuerpo (un vendedor con un cuerpo inválido recibe 403).
- **404:** se informa primero el proveedor y luego la primera variante inexistente (por id); `detalle: {"recurso": "proveedor" | "variante" | "compra", "id": n}`. Un id fuera del rango de INTEGER en la ruta es 404 (como en M2).
- **Proveedor inactivo y producto inactivo:** ambos admiten compras. Desactivar un proveedor solo lo oculta al elegir proveedor en compras nuevas de la interfaz; no anula su historial ni impide registrar una factura suya que llegó tarde. Es el mismo criterio de RN-08 para productos y variantes (la spec no lo prohíbe).
- **Movimientos:** el `motivo` de cada `entrada_compra` es `"Compra #<id>"`, con la compra como origen y el administrador que la registra como usuario. El orden de `articulos` en la respuesta es el enviado.
- **`numero_documento`** no es único: la spec no lo pide y rechazar un documento repetido impediría registrar una compra real mal digitada.
- **Listado:** ordenado por `id` descendente (más reciente primero; como en M6). Las filas llevan los mismos campos que el detalle **menos `articulos`**, que solo trae `GET /api/compras/{id}`. `desde` y `hasta` son días de `America/Panama` inclusivos (como en M6); `desde > hasta` da 422 (campo `hasta`). `proveedor_id` inexistente da lista vacía. Los ids y la paginación fuera de rango dan 422.
- No hay rutas para editar o borrar compras: `PUT`, `PATCH` y `DELETE` dan 405 `METODO_NO_PERMITIDO`.

## 7. M4 Ventas y devoluciones

### POST /api/ventas/calcular
Calcula **sin guardar** ni descontar stock, para que la pantalla muestre los totales del backend. Mismo cuerpo y misma respuesta que `POST /api/ventas`, pero con `200` y sin `id` ni `fecha`. Errores: los mismos, incluido `409 STOCK_INSUFICIENTE`.

### POST /api/ventas (ADM, VEN)
Solicitud (solo variante y cantidad; cualquier otro campo, como `descuento` o `precio`, da 422):
```json
{"articulos": [{"variante_id": 12, "cantidad": 2}, {"variante_id": 31, "cantidad": 1}], "notas": null}
```
`201` (vista ADM; para VEN faltan `costo_unitario` y `descuento_limitado`):
```json
{"id": 101, "fecha": "2026-12-14T15:30:00-05:00", "usuario": {"id": 2, "nombre": "Luis Mora"},
 "subtotal": "85.50", "descuento_total": "4.00", "base_imponible": "81.50",
 "itbms_pct": "7.00", "itbms": "5.71", "total": "87.21",
 "articulos": [
  {"id": 201, "variante_id": 12, "sku": "CAM-M-AZU", "producto": "Camiseta", "talla": "M", "color": "azul",
   "cantidad": 2, "precio_unitario": "20.00", "costo_unitario": "9.00",
   "promocion": {"id": 4, "nombre": "Camisetas 10 %", "descuento_pct": "10.00"},
   "descuento_pct": "10.00", "descuento_monto": "4.00", "descuento_limitado": false,
   "cantidad_devuelta": 0, "importe_bruto": "40.00", "importe_neto": "36.00"},
  {"id": 202, "variante_id": 31, "sku": "JEAN-32-NEG", "producto": "Jean slim", "talla": "32", "color": "negro",
   "cantidad": 1, "precio_unitario": "45.50", "costo_unitario": "22.00", "promocion": null,
   "descuento_pct": "0.00", "descuento_monto": "0.00", "descuento_limitado": false,
   "cantidad_devuelta": 0, "importe_bruto": "45.50", "importe_neto": "45.50"}]}
```
(Ejemplo A de RN-12.) Errores: 409 `STOCK_INSUFICIENTE` (`detalle` lista todos los artículos sin stock), 409 `PRODUCTO_INACTIVO`, 404, 422 (artículo repetido, `cantidad <= 0`, campos prohibidos). Atómica (RN-11).

### GET /api/ventas, GET /api/ventas/{id}
`GET /api/ventas?desde=&hasta=&usuario_id=&pagina=` lista ventas (sin `articulos`, con `usuario`, `total`, `fecha`); `{id}` devuelve la venta completa como arriba; cada artículo incluye `cantidad_devuelta` (unidades ya devueltas de esa línea, 0 si ninguna), para que la interfaz sepa cuánto queda por devolver. ADM y VEN; VEN sin costos **[Propuesta]**.

Reglas de las ventas (decididas en el issue #7, la spec no las fijaba):

- **Cuerpo:** `articulos` lleva de 1 a 200 artículos (como en compras), sin variantes repetidas (422, campo `articulos`); `variante_id`, entero de 1 a 2 147 483 647; `cantidad`, entero de 1 a 2 147 483 647; `notas`, opcional, hasta 2000 caracteres, recortada, sin carácter nulo y `null` si queda en blanco. Cualquier otro campo, también dentro de un artículo (`precio_unitario`, `descuento`, `costo_unitario`, `total`...), da 422 (RN-14), igual para ADM y VEN. Ambas rutas de escritura aceptan los dos roles; sin token, 401.
- **Orden de los errores:** 404 (primera variante inexistente por id, `detalle: {"recurso": "variante", "id": n}`), 409 `PRODUCTO_INACTIVO` (`detalle`: lista de `{variante_id, sku, producto}` con todas las variantes de productos inactivos; se informa antes que el stock), 409 `STOCK_INSUFICIENTE` (todos los artículos faltantes, por `variante_id`) y, al final, 422 si un importe no cabe en `NUMERIC(12,2)` (campo `articulos`: el `subtotal` o el `total` superaría 9 999 999 999.99).
- **`calcular`:** misma validación y mismos cálculos que `POST /api/ventas`, pero 200, sin guardar, sin movimientos y **sin bloquear** las variantes (el stock que lee es una vista previa; la venta real lo vuelve a comprobar con bloqueo). La respuesta no lleva `id` ni `fecha` de la venta ni `id` en los artículos, y sí `usuario` (quien consulta), `notas` y `articulos` en el orden enviado.
- **Respuesta:** además de lo del ejemplo, la venta lleva `notas` (`null` si no hay). Los artículos salen en el orden enviado. `producto`, `talla`, `color` y `sku` se leen de la variante actual; los importes, precios, costos y descuentos son los congelados (RN-13). Sin promoción aplicable, `promocion` es `null`, `descuento_pct` y `descuento_monto` son `"0.00"` y `descuento_limitado` es `false`. Con promoción, `promocion` trae el `id`, el `nombre` y el `descuento_pct` que tenía al vender (congelados, RN-13): renombrar o editar la promoción después no cambia la venta.
- **Tasa de ITBMS:** variable de entorno `ITBMS_PCT` (7.00 por defecto, de 0 a 100 con 2 decimales); cada venta guarda la que usó en `itbms_pct`.
- **Movimientos:** un movimiento `venta` por artículo (cantidad negativa), con la venta como origen, quien vende como usuario y motivo `"Venta #<id>"`.
- **GET /api/ventas:** ADM y VEN ven **todas** las ventas (RN-02, decisión de César), no solo las propias; el vendedor nunca recibe costos (las filas del listado no los llevan en ningún rol). Filtros `desde` y `hasta` (días de `America/Panama`, inclusivos; `desde > hasta` da 422 en `hasta`), `usuario_id`, `pagina` y `tamano` (convención de la sección 1). Orden por `id` descendente. Las filas llevan los mismos campos que el detalle **menos `articulos`**. Un id inexistente da 404 `NO_ENCONTRADO` (`recurso: "venta"`). `PUT`, `PATCH` y `DELETE` dan 405.
- `cantidad_devuelta` es la suma de las unidades de esa línea ya devueltas (`detalle_devolucion`), 0 si ninguna; se calcula en la misma consulta que la línea (sin una consulta por artículo). En `POST /api/ventas/calcular` siempre es 0 (issue #9).
- **Producto inactivo y vendedor:** el detalle de `PRODUCTO_INACTIVO` trae `sku` y nombre del producto también al vendedor. Es una excepción consciente a RN-08 (el vendedor no ve productos inactivos en el catálogo): son variantes que él mismo envió, el detalle no lleva costos (RN-09) y la pantalla de venta necesita decirle qué prenda quitar del carrito.
- **Precio leído al vender:** la venta bloquea las variantes, pero lee el precio y el costo del producto sin bloquearlo. Si el administrador cambia el precio en ese mismo instante, la venta puede quedar con el precio anterior; los CHECK de la base siguen garantizando que los importes guardados sean coherentes entre sí. Para una tienda pequeña se acepta.

### POST /api/devoluciones (ADM, VEN)
```json
{"venta_id": 101, "motivo": "Talla equivocada",
 "prendas_en_buen_estado": true,
 "articulos": [{"detalle_venta_id": 201, "cantidad": 1}]}
```
`prendas_en_buen_estado` es obligatorio y debe ser `true` (RN-16). `201`:
```json
{"id": 7, "venta_id": 101, "fecha": "2026-12-15T10:00:00-05:00", "usuario": {"id": 2, "nombre": "Luis Mora"},
 "motivo": "Talla equivocada", "monto_base": "18.00", "monto_itbms": "1.26", "monto_reembolso": "19.26",
 "articulos": [{"detalle_venta_id": 201, "variante_id": 12, "sku": "CAM-M-AZU", "cantidad": 1,
                "monto_base": "18.00"}]}
```
(Ejemplo B de RN-15.) Genera un movimiento `devolucion` por artículo. Errores: 409 `DEVOLUCION_EXCEDE_VENDIDO` (`detalle`: lista de `{detalle_venta_id, vendido, ya_devuelto, solicitado}`), 404, 422 (motivo vacío, `prendas_en_buen_estado` ausente o `false`, artículo repetido, artículo que no pertenece a la venta).
- `GET /api/devoluciones?venta_id=` y `GET /api/devoluciones/{id}`.

Reglas de las devoluciones (decididas en el issue #9, la spec no las fijaba):

- **Cuerpo:** `venta_id` (entero de 1 a 2 147 483 647), `motivo`, `prendas_en_buen_estado` (booleano JSON estricto, ni `1` ni `"true"`; ausente, `null` o `false` da 422 en ese campo, RN-16) y `articulos` (de 1 a 200, sin `detalle_venta_id` repetido: 422 en `articulos`); cada artículo lleva solo `detalle_venta_id` y `cantidad` (entero de 1 a 2 147 483 647). `motivo`: obligatorio, se recorta, de 1 a **150** caracteres (con 150, el motivo del movimiento `"Devolución #<id>: <motivo>"` siempre cabe en los 200 de RN-20), sin carácter nulo ni sustitutos sueltos. Cualquier otro campo, como `monto_reembolso`, `usuario_id` o `precio`, da 422, igual para ADM y VEN.
- **Orden de los errores:** 422 del cuerpo, 404 `NO_ENCONTRADO` (`detalle: {"recurso": "venta", "id": n}`), 422 si un `detalle_venta_id` no pertenece a esa venta (campo `articulos`; vale igual si no existe o es de otra venta) y 409 `DEVOLUCION_EXCEDE_VENDIDO`. El `detalle` del 409 es una **lista**, con un elemento `{detalle_venta_id, vendido, ya_devuelto, solicitado}` por cada artículo que se pasa (ordenada por `detalle_venta_id`); no se devuelve ninguno.
- **Atómica y concurrente:** se bloquea la fila de la venta (`FOR UPDATE`) antes de leer lo ya devuelto, y después las variantes en orden de `id` (RN-22). Dos devoluciones simultáneas de la misma venta se turnan: juntas nunca superan lo vendido ni duplican el ITBMS reembolsado. Un error en cualquier punto deshace todo: sin devolución, detalle, movimientos ni cambio de stock.
- **Respuesta:** la de arriba (`201`). `fecha` es el inicio de la transacción. Los artículos salen en el orden enviado. `monto_base` del artículo es lo reembolsado ahora por esa línea (RN-15). No lleva costos: es la misma para ADM y VEN (RN-09).
- **Movimientos:** un movimiento `devolucion` por artículo (cantidad positiva), con la devolución como origen, quien registra como usuario y motivo `"Devolución #<id>: <motivo>"`.
- **Producto inactivo:** sus variantes admiten devolución (RN-08); el producto no se consulta.
- **GET /api/devoluciones:** ADM y VEN ven todas (RN-02). Filtros `venta_id` (1 a 2 147 483 647; una venta sin devoluciones o inexistente da lista vacía, no 404), `pagina` y `tamano` (sección 1). Orden por `id` descendente. Las filas llevan los mismos campos que el detalle **menos `articulos`**. `GET /api/devoluciones/{id}` devuelve la devolución completa; un id inexistente da 404 (`recurso: "devolucion"`). `PUT`, `PATCH` y `DELETE` dan 405.
- **Reembolso con montos cero:** una devolución parcial de una línea de pocos centavos puede dar `monto_base` o `monto_itbms` en `"0.00"`; se acepta.

## 8. M5 Promociones

Objeto:
```json
{"id": 4, "nombre": "Camisetas 10 %", "descuento_pct": "10.00", "fecha_inicio": "2026-12-01",
 "fecha_fin": "2026-12-31", "categoria": {"id": 2, "nombre": "Camisetas"}, "activa": true, "vigente": true}
```
`categoria: null` = toda la tienda (temporada). `vigente` lo calcula el servidor con RN-17.
- `GET /api/promociones/vigentes` (ADM, VEN): solo las vigentes hoy. Informativo; la venta las aplica sola.
- `GET /api/promociones?activa=&vigente=` (ADM).
- `POST /api/promociones` (ADM) `{nombre, descuento_pct, fecha_inicio, fecha_fin, categoria_id?}` -> `201`. 422 si `fecha_fin < fecha_inicio` o `descuento_pct` fuera de (0, 100].
- `PATCH /api/promociones/{id}` (ADM) cualquier campo, incluido `activa`. No hay DELETE.

Reglas de las promociones (decididas en el issue #8, la spec no las fijaba):

- **Cuerpo de POST:** `nombre` (1 a 100 caracteres, recortado), `descuento_pct`, `fecha_inicio`, `fecha_fin` y `categoria_id` (opcional; ausente o `null` = temporada). `descuento_pct` entra **como texto**, mayor que 0 y como máximo 100, con hasta 2 decimales (`"10"`, `"12.5"` y `"100"` valen; `"0"`, `"100.01"`, `"10.123"` y un número JSON dan 422). Las fechas son `YYYY-MM-DD` de calendario real. Al crear siempre queda `activa: true`. Cualquier campo desconocido (`id`, `vigente`, `activa` al crear, `creado_por`...) da 422; `creado_por` sale del token y nunca del cuerpo.
- **PATCH:** solo cambia lo enviado y exige al menos un campo. `nombre`, `descuento_pct`, `fecha_inicio`, `fecha_fin` y `activa` no admiten `null` (422). `categoria_id: null` la convierte en promoción de temporada; un id la cambia de categoría. Las fechas se validan con el resultado final, contra lo ya guardado: enviar solo `fecha_fin` anterior a la `fecha_inicio` guardada (o solo una `fecha_inicio` posterior a la `fecha_fin` guardada) da 422 en el campo `fecha_fin`; se pueden mover las dos a la vez. `fecha_fin == fecha_inicio` es válido (promoción de un día).
- **Errores:** `categoria_id` inexistente da 404 `NO_ENCONTRADO` con `detalle {"recurso": "categoria", "id": n}`, igual que productos; una promoción inexistente, 404 con `recurso: "promocion"`; `fecha_fin < fecha_inicio` y todo valor inválido, 422 `VALIDACION_FALLIDA` (sin repetir el valor enviado).
- **`vigente`:** `activa` y `fecha_inicio <= hoy <= fecha_fin` con "hoy" de `America/Panama` (RN-17). Cada respuesta lee "hoy" una sola vez. El reloj es la función `hoy()` de `app/reloj.py`, que las pruebas sustituyen.
- **GET /api/promociones:** paginado como los demás listados (sección 1), más recientes primero (`id` descendente). `activa=true|false` y `vigente=true|false` se combinan; `vigente=false` incluye las inactivas, las vencidas y las que aún no empiezan. `activa` y `vigente` no son obligatorios.
- **GET /api/promociones/vigentes:** lista simple (sin paginar, es informativa y acotada por las fechas), con la de mayor `descuento_pct` primero y, en un empate, la de menor `id` (el orden de RN-18). La ven ADM y VEN; el objeto no lleva ningún dato de costo.
- **En la venta (`calcular` y `POST /api/ventas`):** por artículo se elige la promoción de **mayor `descuento_pct`** entre las vigentes que cubren la categoría de su producto o toda la tienda; en un empate, la de **menor `id`**, aunque una sea de categoría y la otra de temporada (RN-18). Se lee "hoy" una vez y se cargan las promociones vigentes en una sola consulta por venta. Una promoción que el administrador edita mientras se está vendiendo puede o no entrar en esa venta (no se bloquea la tabla); la venta guarda lo que usó. El piso de costo (RN-19) se aplica después y no lo cambia la elección.
- `promocion_nombre` se guarda en `detalle_venta` junto con `promocion_id` (ver data-model.md): la respuesta de una venta nunca lee el nombre de la tabla `promociones`.

## 9. M6 Inventario

### GET /api/inventario/movimientos (ADM)
Filtros: `variante_id`, `tipo`, `usuario_id`, `desde`, `hasta`, `pagina`, `tamano`. Orden: más reciente primero, por `id` descendente (`fecha` es el inicio de la transacción y dos movimientos concurrentes pueden empatar o cruzarse).

`desde` y `hasta` (`YYYY-MM-DD`) son **días de `America/Panama`**, inclusivos: un movimiento de las 23:30 hora de Panamá pertenece a ese día aunque en UTC ya sea el siguiente. `desde > hasta` da 422 (campo `hasta`). Fechas extremas (`0001-01-01`, `9999-12-31`) son válidas. `tipo` desconocido, ids fuera de 1 a 2 147 483 647 y paginación fuera de rango dan 422. `fecha` sale en ISO 8601 con el desfase `-05:00`.
```json
{"items": [{"id": 880, "fecha": "2026-12-14T15:30:00-05:00", "variante_id": 12, "sku": "CAM-M-AZU",
  "tipo": "venta", "cantidad": -2, "stock_resultante": 6, "motivo": "Venta #101",
  "usuario": {"id": 2, "nombre": "Luis Mora"}, "venta_id": 101, "compra_id": null, "devolucion_id": null}],
 "total": 1, "pagina": 1, "tamano": 20}
```
`tipo` en: `inventario_inicial`, `entrada_compra`, `venta`, `devolucion`, `ajuste_dano`, `ajuste_extravio`, `ajuste_conteo`.

### POST /api/inventario/ajustes (ADM)
```json
{"variante_id": 12, "tipo": "dano", "cantidad": 1, "motivo": "Mancha de tinta"}
{"variante_id": 12, "tipo": "extravio", "cantidad": 1, "motivo": "No aparece en bodega"}
{"variante_id": 12, "tipo": "conteo", "stock_contado": 5, "motivo": "Conteo físico de diciembre"}
```
`dano` y `extravio` usan solo `cantidad` (entero `>= 1`); `conteo` usa solo `stock_contado` (entero `>= 0`). Enviar el campo del otro tipo, los dos o ninguno da 422 con el `campo` que sobra o falta (`cantidad` o `stock_contado`). Todos los números son enteros JSON hasta 2 147 483 647. `motivo`: obligatorio, se recorta, de 1 a 200 caracteres, sin carácter nulo ni sustitutos sueltos (un texto de solo espacios, tabuladores o saltos de línea cuenta como vacío). Se permiten ajustes en variantes de productos inactivos (RN-08). Los campos desconocidos dan 422.

`201`: `{"movimiento": {...como en el listado...}, "stock": 5}`, donde `stock` es el stock resultante.
Errores: 404 `NO_ENCONTRADO` (`detalle: {"recurso": "variante", "id": n}`), 409 `STOCK_INSUFICIENTE` (restaría más de lo que hay; `detalle` como en la sección 1), 422 `VALIDACION_FALLIDA` y 422 `SIN_DIFERENCIA` (el conteo coincide con el stock). El conteo calcula la diferencia con el stock ya bloqueado, no con uno leído antes (RN-21, RN-22).

No existen rutas para editar o borrar movimientos: `PUT`, `PATCH` y `DELETE` sobre `/api/inventario/movimientos` dan 405 `METODO_NO_PERMITIDO`, y `/api/inventario/movimientos/{id}` no existe en ningún método (404).

## 10. M7 Reportes y alertas (solo ADM)

### GET /api/reportes/ventas-por-dia?desde=&hasta=
Ambos obligatorios (inclusivos). Incluye días sin ventas con ceros.
```json
{"desde": "2026-12-14", "hasta": "2026-12-15",
 "dias": [{"fecha": "2026-12-14", "num_ventas": 1, "ventas_total": "87.21", "devoluciones_total": "0.00", "neto": "87.21"},
          {"fecha": "2026-12-15", "num_ventas": 0, "ventas_total": "0.00", "devoluciones_total": "19.26", "neto": "-19.26"}],
 "totales": {"num_ventas": 1, "ventas_total": "87.21", "devoluciones_total": "19.26", "neto": "67.95"}}
```

### GET /api/reportes/ganancia?desde=&hasta=&limite=
Ambos `desde` y `hasta` obligatorios (inclusivos). `limite` de 1 a 100 (defecto 10). Dinero como texto con 2 decimales; ver RN-24.
```json
{"desde": "2026-12-14", "hasta": "2026-12-15",
 "totales": {"ingresos": "63.50", "costo": "31.00", "ganancia": "32.50"},
 "productos": [{"producto_id": 5, "producto": "Jean slim", "unidades": 1, "ingresos": "45.50", "costo": "22.00", "ganancia": "23.50"},
               {"producto_id": 1, "producto": "Camiseta", "unidades": 1, "ingresos": "18.00", "costo": "9.00", "ganancia": "9.00"}]}
```

### GET /api/reportes/mas-vendidos?desde=&hasta=&agrupar_por=&categoria_id=&limite=
`agrupar_por`: `producto` (defecto) o `talla`. `limite` defecto 10. Unidades netas (RN-24).
```json
{"agrupar_por": "talla", "desde": "2026-12-01", "hasta": "2026-12-31", "categoria": {"id": 3, "nombre": "Jeans"},
 "items": [{"clave": "32", "unidades": 14}, {"clave": "30", "unidades": 9}]}
```
Con `producto`: `{"clave": "Jean slim", "producto_id": 5, "unidades": 23}`.

### GET /api/reportes/valor-inventario
`{"valor_costo": "1840.00", "valor_venta": "3510.50", "unidades": 112, "variantes": 34}`

Reglas de los reportes (decididas en el issue #10, la spec no las fijaba):

- **Permisos:** solo ADM. Sin sesión 401; vendedor 403 (el rol se revisa antes que los parámetros). Solo `GET`: otro método da 405.
- **Parámetros:** `desde` y `hasta` (`YYYY-MM-DD`, días de `America/Panama`, ambos inclusivos) son **obligatorios en `ventas-por-dia`, `ganancia` y `mas-vendidos`** (así el JSON de `mas-vendidos` siempre lleva ambas fechas). Faltan o no son fechas válidas: 422 en ese campo. Como en el resto de la API, una fecha con hora exacta `T00:00:00` se acepta como ese día; con otra hora da 422. `desde > hasta`: 422 en `hasta`. Una fecha como `0001-01-01` o `9999-12-31` es válida.
- **`ventas-por-dia`:** un elemento de `dias` por cada día del rango, en orden cronológico, con ceros si no hubo nada. Un rango de **más de 366 días** da 422 (campo `hasta`): el reporte devuelve una fila por día. Cada venta cuenta en el día de su `fecha` y cada devolución en el día de **su propia** `fecha` (aunque la venta sea de antes del rango, y entonces el `neto` de ese día puede ser negativo). `num_ventas` cuenta ventas, no devoluciones. `totales` es la suma de los `dias`. Las 23:59:59.999999 de Panamá son del día; las 00:00:00 son del día siguiente.
- **`mas-vendidos`:** `unidades` = unidades vendidas en el período menos unidades devueltas en el período (RN-24). Solo aparecen los grupos con **unidades netas mayores que 0**: un grupo con 0 o menos (todo devuelto) no es "más vendido". `limite` es un entero de 1 a **100** (defecto 10); fuera de rango, 422. `categoria_id` es opcional y de 1 a 2 147 483 647 (fuera de rango, 422); una categoría que no existe da 404 `NO_ENCONTRADO` (`detalle: {"recurso": "categoria", "id": n}`); una categoría sin ventas da `items: []`. `categoria` es `{id, nombre}` o `null` si no se filtró. `agrupar_por` distinto de `producto` o `talla`: 422.
  - **Por producto** se agrupa por `producto_id` (dos productos con el mismo nombre son dos elementos). Orden: unidades de mayor a menor y, en un empate, `producto_id` ascendente.
  - **Por talla** se agrupa sin distinguir mayúsculas (`M` y `m` suman juntas) y `clave` es la menor de las escrituras en orden de bytes (`M` antes que `m`). Orden: unidades de mayor a menor y, en un empate, `clave` en orden de bytes (`30` antes que `M`), sin depender de la configuración regional de la base.
- **`ganancia`** (issue #39; solo ADM, no la usan el MCP ni el agente de IA): `ingresos` = Σ `detalle_venta.importe_neto` de las ventas del período (sin ITBMS y con los descuentos) − Σ `detalle_devolucion.monto_base` de las devoluciones del período; `costo` = Σ `costo_unitario` congelado × cantidad vendida − Σ `costo_unitario` congelado de la línea vendida × cantidad devuelta; `ganancia = ingresos − costo`. Nunca usa `producto.precio_costo`, así que cambiar el costo del producto no altera ganancias pasadas (RN-13). Cada devolución cuenta el día en que se hizo (como en `ventas-por-dia`): `unidades`, `ingresos`, `costo` y `ganancia` de un producto, y los totales, pueden ser **negativos** en un período. `productos` incluye todo producto con movimiento en el período, también con ganancia cero o negativa; orden: `ganancia` de mayor a menor y, en un empate, `producto_id` ascendente. `unidades` = vendidas − devueltas en el período. `limite` recorta solo `productos`; **`totales` suma todos los productos**, no solo los mostrados. Sin movimiento: `productos: []` y totales en `"0.00"`. **Sin tope de días** (no devuelve una fila por día, igual que `mas-vendidos`): `0001-01-01` a `9999-12-31` es válido; `desde > hasta`: 422 en `hasta`; `limite` fuera de 1 a 100: 422. Una sola sentencia SQL (la ventana de los totales se calcula antes del límite).
- **`valor-inventario`:** `Σ stock × precio` con el precio **actual** del producto, de todas las variantes (activas o no, con stock cero o no). `unidades` es la suma de stocks y `variantes` cuántas variantes hay. Sin variantes todo es cero.
- **Una lectura consistente:** las cifras de cada reporte se calculan con **una sola sentencia SQL** (una única vista de los datos; con `categoria_id` hay además una lectura previa de la categoría, solo para su nombre y el 404): las ventas, las devoluciones y los totales de una respuesta nunca mezclan dos momentos. Las sumas las hace la base; el número de consultas no depende de los datos ni de los días.

### Alertas de stock
- `GET /api/alertas-stock?estado=abiertas|todas` (defecto `abiertas`):
```json
{"items": [{"id": 9, "variante_id": 31, "sku": "JEAN-32-NEG", "producto": "Jean slim", "talla": "32", "color": "negro",
  "stock_al_emitir": 3, "stock_minimo": 3, "emitida_en": "2026-12-14T15:30:00-05:00",
  "estado_envio": "fallida", "error_envio": "n8n no responde", "repuesta_en": null}],
 "total": 1, "pagina": 1, "tamano": 20}
```
- Solo administrador (vendedor 403, sin sesión 401). `estado` distinto de `abiertas` o `todas`: 422. Orden: más reciente primero. `estado_envio`: `pendiente` (envío en curso, o el proceso murió antes de terminar), `enviada` o `fallida` (`error_envio` con un texto breve). `repuesta_en` con fecha = alerta cerrada.
- El reintento manual de alertas fallidas está diferido (ver `business-rules.md`).

Webhook hacia n8n (carga útil, definida por el backend). Se envía como `POST` JSON a la URL de `N8N_WEBHOOK_URL`, solo después del commit, con tiempo límite `N8N_TIMEOUT_SEGUNDOS` (3 s por defecto), sin seguir redirecciones. Si existe `N8N_WEBHOOK_SECRETO`, va en la cabecera `X-Percha-Secreto` (opcional para el backend; el flujo exportado lo exige con Header Auth). Éxito = respuesta 2xx; el flujo responde antes de mandar el correo, así que `enviada` significa "n8n aceptó el webhook", no "el correo llegó" (revisar las ejecuciones en n8n). Tras un fallo de conexión o de tiempo, el resto de alertas del mismo lote se marcan `fallida` sin reintentar. Sin `N8N_WEBHOOK_URL` la alerta queda `fallida` con `N8N_WEBHOOK_URL no está configurada`.
`{"alerta_id": 9, "variante_id": 31, "sku": "JEAN-32-NEG", "producto": "Jean slim", "talla": "32", "color": "negro", "stock": 3, "stock_minimo": 3, "emitida_en": "2026-12-14T15:30:00-05:00"}`

## 11. M8 Asistente de IA (solo ADM)

### POST /api/asistente/consultas
`{"pregunta": "¿Qué tallas de jeans se vendieron más este mes?"}` (1 a 1000 caracteres).
`200`:
```json
{"respuesta": "Este mes la talla 32 fue la más vendida (14 unidades), seguida de la 30 (9).",
 "herramientas_usadas": [{"nombre": "mas_vendidos",
   "argumentos": {"categoria": "Jeans", "desde": "2026-12-01", "hasta": "2026-12-31", "agrupar_por": "talla"},
   "resultado": {"agrupar_por": "talla", "items": [{"clave": "32", "unidades": 14}, {"clave": "30", "unidades": 9}]}}]}
```
El backend añade al prompt de sistema la fecha de hoy en `America/Panama` (para "este mes", "hoy"). Errores: 503 `ASISTENTE_NO_DISPONIBLE`, 504 `ASISTENTE_TIEMPO_AGOTADO`, 403 para VEN, 422.

Reglas del agente (decididas en el issue #13, la spec no las fijaba):

- **Ciclo:** Ollama (`qwen2.5:3b` por defecto, `OLLAMA_URL`, `OLLAMA_MODELO`) es el modelo y el backend es cliente MCP por stdio: lanza `mcp_server` con el Python de `mcp_server/.venv` (`python -m percha_mcp`, directorio de trabajo `mcp_server`) por cada pregunta y lo cierra siempre al terminar. Al proceso hijo solo se le pasa el entorno mínimo del SDK de MCP y `MCP_DATABASE_URL`; nunca `JWT_SECRET` ni `DATABASE_URL`. El prompt de sistema es corto, en español, con la fecha de hoy, ayer, esta semana (lunes a domingo), este mes y el mes pasado, y la regla de no sumar filas si un resultado viene recortado; la pregunta viaja como mensaje de usuario y los resultados como mensajes de herramienta marcados como datos.
- **Defensas estructurales:** solo se ejecutan las cinco herramientas de la lista blanca, con argumentos validados (fechas `AAAA-MM-DD` reales y `desde <= hasta`, `agrupar_por` `producto`|`talla`, `limite` 1 a 100, textos con su largo máximo y sin carácter nulo, sin argumentos extra; los vacíos o `null` se descartan). Una herramienta inexistente o con argumentos inválidos no llega al MCP: el modelo recibe un error con el formato esperado de cada campo o la lista de campos permitidos, sin el eco de lo que pidió. Antes de validar, `talla`, `sku`, `color`, `producto` y `categoria` numéricos se convierten a texto y `agrupar_por` no distingue mayúsculas. El tiempo agotado de una llamada al MCP (`MCPError` con código `REQUEST_TIMEOUT` del SDK) da `504`. Topes: 5 vueltas con el modelo (`ASISTENTE_MAX_VUELTAS`), 3 herramientas por vuelta y 8 en total, 180 segundos por pregunta (`ASISTENTE_TIEMPO_TOTAL_S`) y 2500 caracteres por resultado de herramienta y 4000 en total (ver Presupuesto de contexto). Al llegar al tope de vueltas se responde con lo obtenido.
- **Respuesta:** `herramientas_usadas` sale de las llamadas que el MCP realmente ejecutó con éxito, no de lo que diga el modelo; cada elemento trae `nombre`, los `argumentos` validados y `resultado`, el dato real que devolvió el MCP (acotado; la interfaz lo muestra junto al texto). **El texto de `respuesta` lo escribe el backend con `resultado`, nunca el modelo** (issue #46, ADR-09): una plantilla por herramienta dice qué se consultó (filtros o período) y copia las cifras de la base; hasta 10 filas, con "Se muestran N de M" si hay más. El modelo solo elige las herramientas y sus argumentos, y todo lo que escriba se descarta. Límite conocido: puede elegir una consulta distinta de la que se quería; por eso la respuesta dice qué se consultó. Estructuralmente no hay ninguna acción de escritura ni acceso a archivos o red. Si ninguna herramienta devolvió datos (no se llamó a ninguna, o todas fueron rechazadas o dieron error), la respuesta es un texto fijo que dice que no hay datos, sin importar lo que haya escrito el modelo: `200` con `herramientas_usadas: []`. El ciclo termina en cuanto todas las consultas de una vuelta salen bien; si alguna falla, el modelo recibe el error y puede corregirla hasta el tope de vueltas. Si al final una parte no se pudo consultar, la respuesta termina con un aviso fijo. La respuesta es texto plano con saltos de línea.
- **`ventas_por_periodo` en el agente:** antes de acotar se omiten los días sin ventas ni devoluciones (todo en cero), se conservan los totales y `dias_sin_movimiento` dice cuántos se omitieron (solo en `resultado`; el modelo no lo recibe porque lo malinterpretaba); eso no cuenta como recorte ni muestra el aviso. El MCP y los reportes no cambian.
- **Presupuesto de contexto:** Ollama corre con `num_ctx` 4096 (memoria limitada). Cada resultado se acota a `ASISTENTE_MAX_RESULTADO` (2500 caracteres) y todos los de una pregunta a `ASISTENTE_PRESUPUESTO_RESULTADOS` (4000; el prompt, las definiciones, la pregunta de hasta 1000 caracteres, el historial y la respuesta ocupan el resto). Un resultado grande nunca se parte: se acortan sus listas, se conservan los totales, `mostrados` pasa a lo realmente visible, `truncado` y `recortado_por_tamano` valen `true`. Si no queda espacio para otra herramienta, el modelo recibe un error claro y esa herramienta no se ejecuta. En ese caso la `respuesta` termina con un aviso fijo. Un resultado recortado no lo lleva: sus totales son los de la base y el texto dice cuántas filas se muestran. Si Ollama informa `prompt_eval_count` y supera el 85 % de `num_ctx`, se registra una advertencia.
- **Errores:** Ollama apagado, modelo no descargado, `mcp_server/.venv` ausente, MCP sin configurar o caído, o ya hay otra pregunta en curso (un solo uso simultáneo por la memoria del equipo): `503 ASISTENTE_NO_DISPONIBLE` con un mensaje fijo y `detalle: null`, sin URL, rutas, claves ni trazas. Tiempo total superado: `504 ASISTENTE_TIEMPO_AGOTADO`. `422` si `pregunta` es vacía, solo espacios, de más de 1000 caracteres, tiene un carácter nulo o hay campos extra.
- **Sin retener recursos:** el rol se comprueba con una sesión de base de datos propia que se cierra antes de llamar al agente, así que no se mantiene una conexión mientras se espera al modelo. El ciclo corre en un hilo con su propio bucle de eventos (necesario para lanzar procesos en Windows aunque uvicorn arranque con `--reload`), así que no bloquea la API. Es un hilo daemon propio: el apagado de la API no espera a una pregunta en curso. Si el cliente se desconecta, el asistente sigue ocupado (otras preguntas reciben 503) hasta que el hilo termine o se agote el tiempo máximo.

### Herramientas MCP (referencia; no son rutas HTTP)
Solo lectura, mismas definiciones que los reportes (RN-24, RN-25). Fechas inclusivas.

| Herramienta | Parámetros | Devuelve |
|---|---|---|
| `consultar_stock` | `sku?`, `producto?`, `categoria?`, `talla?`, `color?` | Variantes con stock y stock mínimo |
| `stock_bajo` | ninguno | Variantes con `stock <= stock_minimo` |
| `ventas_por_periodo` | `desde`, `hasta` | Totales por día, como `ventas-por-dia` |
| `mas_vendidos` | `desde`, `hasta`, `categoria?` (sin distinguir mayúsculas), `agrupar_por` (`producto`\|`talla`), `limite?` | Como `mas-vendidos` |
| `valor_inventario` | ninguno | Como `valor-inventario` |

Reglas del servidor MCP (decididas en el issue #12, la spec no las fijaba):

- **Transporte y conexión:** stdio. Se conecta con `MCP_DATABASE_URL` (rol `mcp_lector`, solo `SELECT`, sin `usuarios`) y nunca con `DATABASE_URL`; sin esa variable no arranca y el error no muestra credenciales. Tampoco arranca si su conexión es superusuario o puede escribir (también por columna), crear objetos en `public`, usar secuencias o leer cualquier columna de `usuarios`. Sus sesiones abren con `default_transaction_read_only=on` como segunda capa; la protección real son los permisos del rol. Cualquier otro error de la base da un mensaje fijo, sin SQL ni parámetros. Los errores salen por stderr.
- **Mismos resultados que los reportes:** `ventas_por_periodo`, `mas_vendidos` y `valor_inventario` llaman a las funciones de `app.services.reportes` y devuelven el mismo JSON que `GET /api/reportes/ventas-por-dia`, `/mas-vendidos` y `/valor-inventario` (dinero como texto con 2 decimales). `stock_bajo` devuelve lo mismo que `GET /api/variantes?stock_bajo=true` y `consultar_stock` lo mismo que `GET /api/variantes` con sus filtros, en el mismo orden (`sku`, `id`).
- **Entradas:** `desde` y `hasta` son obligatorios en `ventas_por_periodo` y `mas_vendidos` (`AAAA-MM-DD`, inclusivos, máximo 366 días en `ventas_por_periodo`). `agrupar_por` es `producto` (defecto) o `talla`; `limite` va de 1 a 100 (defecto 10). `categoria` se compara sin distinguir mayúsculas ni espacios en los extremos; una categoría que no existe en `mas_vendidos` es un error claro ("No existe la categoría ..."), y en `consultar_stock` da una lista vacía. En `consultar_stock`: `sku` es exacto (sin distinguir mayúsculas), `producto` es "contiene" (`%` y `_` valen como letras), `categoria`, `talla` y `color` son iguales sin distinguir mayúsculas; los filtros se combinan con Y y un texto vacío equivale a no filtrar. Largos máximos: `sku` 40, `producto` 150, `categoria` 80, `talla` 20, `color` 30; sin carácter nulo.
- **Resultado de `consultar_stock` y `stock_bajo`:** `{"total", "unidades", "mostrados", "truncado", "items"}` con tope de **100** variantes (`total`, `unidades` e `items` salen de una sola sentencia). `unidades` es la suma del stock de todas las variantes que cumplen, también las que no se muestran. Cada ítem: `variante_id`, `sku`, `producto_id`, `producto`, `categoria`, `talla`, `color`, `stock`, `stock_minimo`, `stock_bajo` y `producto_activo`. No lleva precios ni costos. Incluye variantes de productos inactivos, como el listado del administrador.
- **Errores:** una entrada inválida o una categoría inexistente devuelve un error de herramienta (`isError`) con un mensaje en español; un fallo de conexión o de permiso de la base devuelve un mensaje fijo sin credenciales ni detalles internos.
- **Datos no confiables (RN-26):** lo que viene de la base se devuelve como dato; las descripciones de las herramientas no cambian según los datos.
