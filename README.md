# Percha: inventario y ventas

Sistema web de inventario y ventas para una tienda de ropa pequeña (Percha). Proyecto final de Tópicos Especiales II (UTP, FISC).

- [Plan del proyecto](PROYECTO.md)
- [Problema y outcome](specs/outcome.md)
- [Arquitectura original](docs/arquitectura-original.jpg)
- [Validación completa](docs/validacion.md)

## Qué hace

Proyecto terminado: los ocho módulos aprobados funcionan y están validados contra sus criterios de aceptación ([resultados](docs/validacion.md)).

| Módulo | Qué incluye |
|---|---|
| Usuarios y roles | Sesión con JWT, contraseñas Argon2 y permisos de administrador y vendedor en cada ruta |
| Catálogo | Categorías, productos y variantes por talla y color, con SKU, stock y stock mínimo |
| Compras | Proveedores y entradas que suben el stock |
| Ventas y devoluciones | Descuento, ITBMS y total calculados por el backend; nunca se vende sin stock; devoluciones totales o parciales |
| Promociones | Por temporada o categoría, sin bajar del costo |
| Inventario | Ajustes y un movimiento con usuario y motivo por cada cambio de stock |
| Alertas y reportes | Aviso de stock bajo por correo con n8n; ventas por día, ganancia, más vendidos y valor del inventario |
| Asistente de IA | Responde preguntas del administrador con Ollama, que consulta la base por un servidor MCP de solo lectura |

El vendedor nunca recibe costos ni entra a compras, ajustes, reportes, alertas o asistente. El contrato de la API está en [`specs/api.md`](specs/api.md).

**Limitación conocida:** el texto que redacta el modelo local puede equivocarse, sobre todo al sumar o contar. La pantalla muestra junto a la respuesta los datos reales que devolvió la base, que son los que valen.

## Entregables

| Pide el enunciado | Dónde está |
|---|---|
| Repositorio, issues, commits y PRs | [GitHub](https://github.com/CesarGarcia08/inventarioVentas): una rama y un PR por issue; los commits de agentes llevan `Co-Authored-By` |
| Pruebas automatizadas y unitarias | `backend/tests/`, `mcp_server/tests/`, `frontend/src/` y `frontend/e2e/`; corren en [GitHub Actions](.github/workflows/ci.yml), salvo las de navegador |
| Historial de cambios | [`CHANGELOG.md`](CHANGELOG.md) |
| Modelo de datos | [`specs/data-model.md`](specs/data-model.md) |
| Arquitectura | [Original](docs/arquitectura-original.jpg) y [final](specs/architecture.md) |
| AI Development Log | [`docs/ai-log.md`](docs/ai-log.md) |
| Specs | [Outcome](specs/outcome.md), [reglas](specs/business-rules.md), [API](specs/api.md), [criterios de aceptación](specs/acceptance-criteria.md) y [decisiones](docs/decisions.md) |
| Presentación | [Láminas](docs/presentacion/Percha_presentacion.pptx) y [guion](docs/presentacion/guion.md) |

Para ver el sistema con datos: [Configuración](#configuración), [Backend](#backend), [Preparar la demostración](#preparar-la-demostración) y [Frontend](#frontend).

## Requisitos

- Python 3.12 o superior y [uv](https://docs.astral.sh/uv/)
- Node.js 24 y npm
- PostgreSQL 17 en `localhost:5432`

## Configuración

Todos los comandos son para Windows PowerShell, desde la raíz del repositorio.

```powershell
Copy-Item .env.example .env
```

Edita `.env` y pon tu usuario y clave de PostgreSQL en `DATABASE_URL`. Crea antes las bases `percha` y `percha_test` si quieres usarlas, con codificación UTF-8 y el idioma por defecto de la instalación (no `C`: no reconoce Ñ ni acentos al comparar mayúsculas). El archivo `.env` no se sube a Git.

`JWT_SECRET` es obligatorio (mínimo 32 caracteres, sin valor por defecto); la API no arranca sin él. Genera uno propio:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`JWT_EXPIRA_MINUTOS` (opcional) cambia la duración de la sesión, 60 minutos por defecto. `ITBMS_PCT` (opcional) cambia la tasa de ITBMS de las ventas, 7.00 por defecto; cada venta guarda la tasa que usó.

## Backend

```powershell
cd backend
uv sync
uv run python -m alembic upgrade head
uv run python -m uvicorn app.main:app --reload
```

Se usa `python -m` porque el Control de aplicaciones de Windows puede bloquear los lanzadores `.exe` que genera `uv`. Por el mismo motivo `pyproject.toml` instala SQLAlchemy en Python puro, en todos los sistemas: puede ser algo más lenta que la compilada (no se midió) y `uv lock --upgrade` no la actualiza; hay que cambiar su URL a mano.

`alembic upgrade head` crea o actualiza las tablas en la base de `DATABASE_URL`. Repítelo después de cada cambio de modelos.

La API queda en <http://127.0.0.1:8000> (documentación en `/docs`). Comprobar la salud:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/salud
```

Con PostgreSQL disponible responde `200` y `{"estado":"ok","base_de_datos":"disponible"}`. Si PostgreSQL no responde, devuelve `503` y `{"estado":"degradado","base_de_datos":"no_disponible"}`, sin datos de la conexión; el detalle del error queda en el registro del servidor. Si falta `DATABASE_URL` o `JWT_SECRET`, la API no arranca: hay que crear el archivo `.env`.

### Primer usuario

La API de usuarios está diferida, así que el primer administrador se crea con un comando que pide la contraseña por teclado (mínimo 8 caracteres; no se muestra ni queda en el historial). No hay usuarios ni contraseñas por defecto.

```powershell
cd backend
uv run python -m app.crear_usuario --nombre "Ana Pérez" --email ana@percha.test --rol administrador
```

`--rol` es `administrador` o `vendedor`. Con ese usuario: `POST /api/auth/login` devuelve un token que se envía como `Authorization: Bearer <token>`.

### Preparar la demostración

`python -m app.preparar_demo` deja una base aparte, `percha_demo`, con datos ficticios de una tienda de ropa en Panamá, listos para la demostración: 5 categorías (incluida Jeans), 13 productos con varias tallas y colores (52 variantes), 4 proveedores, compras, unas 170 ventas repartidas en los últimos 45 días **respecto de hoy** (zona `America/Panama`), con ventas de hoy, de ayer y del mes anterior, varias devoluciones (en el mes actual hay un día con neto negativo), 6 promociones vigentes (una por categoría y una de toda la tienda) y una vencida, un artículo con descuento limitado por el costo (RN-19), variantes con stock bajo y agotadas. Todo se crea con los servicios reales (`app/services/`), así que se cumplen las reglas y el stock es igual a la suma de los movimientos; después solo se reponen las fechas de cada documento y de sus movimientos para repartir la historia. La semilla es fija: el mismo día da siempre el mismo resultado.

**1. Crear la base en pgAdmin (una vez).** El usuario de la aplicación no tiene `CREATEDB`, así que la crea un administrador: en pgAdmin, conectado como `postgres`, clic derecho en *Databases > Create > Database...*; *Database* `percha_demo`; *Owner* `percha` (el mismo usuario de `DATABASE_URL`); en la pestaña *Definition*, *Encoding* UTF8 y el mismo *Collation* y *Character type* que la base `percha` (míralos en sus *Properties*; no uses `C`). Guarda. Si no existe, el comando lo dice con estos pasos y termina con un código distinto de 0.

**2. Correr el comando el mismo día de la demostración** (las fechas se calculan desde hoy: si lo corriste ayer, repítelo para que haya ventas de hoy; desde `backend/`; con el backend de la base demo apagado, porque vacía las tablas):

```powershell
cd backend
uv run python -m app.preparar_demo
```

Toma `DATABASE_URL` del `.env` y cambia **solo** el nombre de la base a `percha_demo`. Se niega a seguir si la base a la que de verdad se conecta (`SELECT current_database()`) no termina en `_demo`: nunca escribe en `percha`. Pide por teclado, con repetición, la contraseña del administrador y la del vendedor (mínimo 8 caracteres; no existen por defecto y no quedan en el repositorio ni se muestran). Aplica las migraciones hasta `head`, vacía los datos y los crea todo en una sola transacción: si algo falla no queda nada a medias, y se puede repetir las veces que quieras con el mismo resultado. Al final imprime el resumen (registros por tabla, ventas y neto del mes, el SKU de la demostración y los correos) sin mostrar URLs ni claves.

| Usuario | Correo | Rol |
|---|---|---|
| Carmen Rodríguez | `admin@percha.test` | administrador |
| Luis Batista | `vendedor@percha.test` | vendedor |

La prenda para la demostración en vivo es el SKU **`JEAN-32`** (Jean slim fit, talla 32, azul): queda a **una** unidad de su stock mínimo (stock 6, mínimo 5) y sin alerta abierta, así que una venta de 1 unidad dispara la alerta y, con n8n encendido, el correo. Preparar la demostración **nunca** manda un webhook ni un correo, aunque el `.env` tenga `N8N_WEBHOOK_URL`: las alertas que resultan (las variantes con stock bajo o agotadas) quedan `fallida` con el motivo «No enviada: alerta creada al preparar la demostración, sin avisar a n8n», nunca `enviada`. Si el rol `mcp_lector` existe, el comando le da en `percha_demo` los mismos `SELECT` que `mcp_server/sql/crear_rol_mcp_lector.sql` (nunca sobre `usuarios`); si no existe, lo avisa y sigue, y el asistente de IA no podrá consultar esa base hasta que un administrador de PostgreSQL ejecute ese script en `percha_demo`.

**3. Apuntar el `.env` a la base demo.** Cambia el nombre de la base a `percha_demo` en `DATABASE_URL` y en `MCP_DATABASE_URL` (la clave y el usuario no cambian) y reinicia el backend. **Para volver a los datos reales**, vuelve a poner `percha` en esas dos variables y reinicia: la base `percha` no se tocó.

Las pruebas (`tests/test_preparar_demo.py`) siembran `percha_test` con la misma función (`sembrar(..., sufijo="_test")`), comprueban que el comando se niega ante otras bases y que no sale ningún webhook.

### Pruebas y análisis del backend

```powershell
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -rs
```

La prueba que necesita PostgreSQL real lee `TEST_DATABASE_URL` de la terminal o del archivo `.env`. En local, si no está definida, se omite y `-rs` lo muestra. También se puede definir solo para la terminal actual:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://usuario:clave@localhost:5432/percha_test"
uv run pytest -rs
```

La base de `TEST_DATABASE_URL` debe terminar en `_test`: las pruebas aplican y deshacen migraciones y borran los usuarios, y se niegan a correr contra otra base. Ahí se prueban las migraciones (subir, bajar y volver a subir, y que los modelos coincidan con ellas).

En GitHub Actions (variable `CI`) esa prueba no se puede omitir: si falta la variable, falla.

## Frontend

En otra terminal, con el backend en marcha:

```powershell
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. Vite reenvía `/api` al backend en el puerto 8000, por eso el backend no usa CORS.

### Estructura del frontend

`frontend/src/` se organiza así: `api/` (cliente único de la API y una función por ruta), `sesion/` (sesión y token en `sessionStorage`), `componentes/` (menú, campos, avisos, estados y paginación), `paginas/` (una por pantalla), `utilidades/` y `pruebas/` (ayudas de Vitest). Las rutas son `/iniciar-sesion`, `/` (Inicio, distinto para cada rol), `/productos`, `/categorias`, `/proveedores`, `/compras`, `/inventario/ajustes`, `/inventario/movimientos`, `/ventas` (con `/ventas/nueva`, `/ventas/:id` y `/ventas/:id/devolver`), `/devoluciones` y `/promociones` (con `/promociones/nueva` y `/promociones/:id/editar`, solo administrador), y el grupo «Negocio» del menú, solo administrador: `/reportes` (ventas por día, más vendidos y valor del inventario, con gráficos de CSS sin librerías y su tabla alternativa), `/alertas` (alertas de stock; «enviada» significa que n8n aceptó el aviso, no que el correo llegó) y `/asistente` (chat con la IA: junto al texto del modelo se muestran los datos reales que devolvió cada herramienta, en tablas; una pregunta puede tardar cerca de 2 minutos). El vendedor ve Inicio, Productos, Ventas, Devoluciones y las promociones vigentes; si escribe una dirección de administrador vuelve a Productos. Los totales de una venta, de un comprobante y de un reembolso siempre son los que devuelve el backend (`POST /api/ventas/calcular`, `POST /api/ventas`, `POST /api/devoluciones`): React no suma dinero. El carrito de la venta en curso se guarda en `sessionStorage` por usuario, así que no se pierde si la sesión vence. La tipografía Archivo (licencia OFL, aviso en `src/fuentes/LICENCIA-ARCHIVO.txt`) se sirve desde `src/fuentes/archivo.woff2`, sin internet. El diseño visual sigue la maqueta aprobada (menú de mezclilla, hilo mostaza, perchero animado del inicio de sesión en `componentes/Perchero.jsx`, prendas SVG en `componentes/Prenda.jsx`); el boceto funcional original está en `docs/bocetos/issue-14.html`. Las pantallas usan solo lo que devuelve la API: el listado de productos no trae variantes, así que sus colores se leen aparte de `GET /api/variantes` (`utilidades/catalogo.js`) y las tallas y el stock se ven en el detalle. En computadora, el logo reduce el menú a solo iconos; la elección se guarda en `localStorage` (`percha.menu`).

### Pruebas y análisis del frontend

```powershell
cd frontend
npm run lint
npm test
npm run build
```

### Pruebas en el navegador (Playwright)

Requieren Google Chrome y haber corrido `uv sync` en `backend/` (el `webServer` de Playwright levanta el backend y Vite, o reutiliza los que ya estén corriendo). Las pruebas de la interfaz simulan `/api` con `page.route` (`frontend/e2e/apiFalsa.js`): no escriben en la base ni usan sus usuarios. Si los puertos 5173 u 8000 están ocupados, define `PERCHA_PUERTO_WEB` y `PERCHA_PUERTO_API` (por ejemplo `$env:PERCHA_PUERTO_WEB = "5183"`).

```powershell
cd frontend
npm run e2e
npm run e2e:ver
```

`e2e` corre las pruebas en tamaño de escritorio y de celular y guarda capturas en `test-results/`; `npx playwright show-report` abre el informe. `e2e:ver` abre una ventana para verlas paso a paso. No corren en la integración continua.

El `webServer` de Playwright reutiliza lo que ya responda en el puerto de la API (`/docs`); como estas pruebas simulan `/api`, basta con cualquier servidor mínimo en ese puerto si no quieres levantar el backend. `e2e/capturas.spec.js` solo corre si defines `PERCHA_CAPTURAS` con una carpeta: guarda ahí capturas de las pantallas de ventas, devoluciones, promociones, reportes, alertas y asistente en escritorio y celular.

## Alertas de stock bajo con n8n

Cuando una variante llega a su stock mínimo (`stock <= stock_minimo`) el backend registra una alerta en `alertas_stock` y, **después** de confirmar la operación, envía un webhook a n8n; n8n manda el correo al administrador. No se repite hasta que el stock supere el mínimo (RN-23). Si n8n está apagado o `N8N_WEBHOOK_URL` no está configurada, la venta se completa igual y la alerta queda `fallida` con el motivo; el administrador la ve en `GET /api/alertas-stock` (`?estado=todas` incluye las cerradas). Una alerta `pendiente` es un envío en curso o interrumpido; sigue visible. El reintento manual está diferido. **`enviada` significa que n8n aceptó el webhook** (el flujo responde antes de mandar el correo), no que el correo llegó: si no llega, revisa las *Executions* del flujo en n8n. Las variantes que ya estaban en o bajo el mínimo antes de la migración `0009` no tienen alerta hasta su siguiente movimiento o cambio de `stock_minimo`. Al arrancar la API, las alertas `pendiente` con más de 2 minutos pasan a `fallida` ("envío interrumpido"); al apagarla no se espera la cola de envíos.

**Importar el flujo y poner la credencial SMTP (una vez, lo hace César en n8n):**

1. En n8n: *Workflows > Import from File* y elige `automations/n8n/alerta-stock-bajo.json` (Webhook seguido de *Send Email*; el flujo se importa inactivo y no trae credenciales).
2. Abre el nodo **Enviar correo al administrador**, crea o elige una credencial **SMTP** (servidor, puerto, usuario y clave de la cuenta de correo; solo vive en n8n) y cámbiala en el campo *Credential*.
3. En el nodo **Webhook alerta de stock** (autenticación *Header Auth*) crea una credencial **Header Auth** con *Name* `X-Percha-Secreto` y *Value* un secreto largo que inventes; el mismo valor va en `N8N_WEBHOOK_SECRETO` del backend (paso 5). El JSON no trae ni la credencial ni el secreto. Sin el secreto en el backend, n8n responde 403 y la alerta queda `fallida`.
4. En el nodo de correo reemplaza los marcadores `percha-alertas@example.com` (remitente) y `administrador@example.com` (destinatario) por los correos reales.
5. Activa el flujo (*Active*). Copia la **Production URL** del nodo Webhook (por ejemplo `http://localhost:5678/webhook/percha-stock-bajo`).
6. En el `.env` del backend: `N8N_WEBHOOK_URL=<esa URL>` y `N8N_WEBHOOK_SECRETO=<el mismo valor>` (ver `.env.example`; también `N8N_TIMEOUT_SEGUNDOS`, 3 por defecto) y reinicia el backend.
7. Prueba: lleva una variante al mínimo con una venta y revisa que llegue el correo y que la alerta salga `enviada`.

El texto del correo es texto plano y los datos de la alerta (producto, SKU...) se tratan como datos, no como instrucciones ni HTML. Las pruebas automáticas nunca envían un webhook real: sustituyen el envío y usan un servidor HTTP falso local. El envío del correo por SMTP solo se prueba a mano con n8n encendido.

## Servidor MCP (solo lectura)

`mcp_server/` es un proceso aparte (Python, uv y el SDK oficial `mcp`) con exactamente cinco herramientas: `consultar_stock`, `stock_bajo`, `ventas_por_periodo`, `mas_vendidos` y `valor_inventario` (RN-25). Reutiliza `app.services.reportes` del backend (se agrega `backend/` al `sys.path`; el backend no es un paquete instalable), así que los resultados coinciden con los reportes. El agente del backend (issue #13) lo consume como cliente MCP por **stdio** (sección siguiente).

**1. Crear el rol de solo lectura (una vez, lo hace un administrador de PostgreSQL).** En pgAdmin, conectado a la base `percha`, abre y ejecuta `mcp_server/sql/crear_rol_mcp_lector.sql`. El script es idempotente y no trae contraseña: crea `mcp_lector` y le da `SELECT` tabla por tabla (nunca `ALL TABLES`, para no exponer `usuarios`). El script también quita membresías y privilegios previos del rol, lo deja con `default_transaction_read_only = on` (segunda capa; la protección real son los permisos) y no cambia permisos de `PUBLIC` ni de otros roles; `TEMP` viene de `PUBLIC` y no se revoca (limitación aceptada). Después, en otra consulta que no se guarda en el repositorio: `ALTER ROLE mcp_lector PASSWORD '<clave>';`. Mientras no se asigne la clave, si `pg_hba.conf` usa `trust` para esa conexión el rol entra sin clave: asígnala antes de usar el servidor y no dejes `trust` en una base real. Una tabla nueva que necesite una herramienta requiere su propio `GRANT` en ese script y volver a ejecutarlo; `alertas_stock` (issue #11) no se concede a propósito, porque ninguna de las cinco herramientas la usa.

**2. Configurar la conexión.** El servidor usa su propia variable `MCP_DATABASE_URL` (en la terminal o en `.env`, ver `.env.example`) y nunca `DATABASE_URL`; sin ella no arranca y lo dice sin mostrar credenciales. También se niega a arrancar si esa conexión es superusuario o puede escribir (incluso por columna), crear objetos en `public`, usar secuencias o leer cualquier columna de `usuarios`. Sus sesiones abren con `default_transaction_read_only=on`, solo como segunda capa.

```powershell
cd mcp_server
uv sync
$env:MCP_DATABASE_URL = "postgresql+psycopg://mcp_lector:CLAVE@localhost:5432/percha"
uv run python -m percha_mcp
```

El comando arranca el servidor por stdio (solo el protocolo sale por stdout; los mensajes van a stderr). El proceso debe lanzarse con directorio de trabajo `mcp_server` y su propia venv: desde la raíz, `uv run --directory mcp_server python -m percha_mcp`. Un cliente MCP (el agente del backend) lo lanza con `command = uv`, `args = ["run", "--directory", "<ruta>/mcp_server", "python", "-m", "percha_mcp"]`, o con el Python de `mcp_server/.venv` y `cwd = mcp_server`.

Pruebas y análisis (usan `TEST_DATABASE_URL`, una base `*_test`; no tocan el rol `mcp_lector` real):

```powershell
cd mcp_server
uv run ruff check .
uv run ruff format --check .
uv run pytest -rs
```

Las pruebas del rol y de la conexión por stdio crean `mcp_lector_test` con el mismo script SQL, así que el usuario de `TEST_DATABASE_URL` necesita poder crear roles (en CI `percha` es superusuario). En local, si no puede, esas pruebas se omiten con el motivo visible (`-rs`) y las demás corren con la conexión de ese usuario, que no está limitada a solo lectura; en CI no se omite nada.

## Asistente de IA (consultas en lenguaje natural)

`POST /api/asistente/consultas` (solo administrador, `api.md` sección 11) responde preguntas como "¿Qué tallas de jeans se vendieron más este mes?". El código está en `backend/app/agent/`: Ollama con `qwen2.5:3b` decide qué herramientas llamar y el backend las ejecuta como cliente MCP por stdio contra `mcp_server`, que lanza como proceso hijo por pregunta (con `mcp_server/.venv`, `python -m percha_mcp`, solo con `MCP_DATABASE_URL` en su entorno; nunca recibe `JWT_SECRET` ni `DATABASE_URL`) y cierra siempre. Solo existen las cinco herramientas de solo lectura y cada respuesta trae el dato real que devolvieron (`resultado`). **El texto lo redacta el modelo (4B) y no se verifica contra esos datos**: puede equivocarse, así que las cifras importantes deben contrastarse con `resultado` o con los reportes. Si ninguna herramienta devolvió datos el asistente dice que no hay datos; si el resultado fue muy grande se recorta (presupuesto de contexto de `num_ctx` 4096) y la respuesta lo avisa. El backend agrega a sus dependencias `mcp` y `httpx2` (ADR-07).

Para usarlo:

1. Haz el paso del servidor MCP de arriba (rol `mcp_lector`, `MCP_DATABASE_URL`, y `uv sync` dentro de `mcp_server`).
2. Instala [Ollama](https://ollama.com) y descarga el modelo: `ollama pull qwen2.5:3b` (unos 1,9 GB en disco y 2,2 GB en memoria según Ollama; ver ADR-08).
3. Variables opcionales en `.env` (ver `.env.example`): `OLLAMA_URL` (`http://localhost:11434`), `OLLAMA_MODELO` (`qwen2.5:3b`), `MCP_PYTHON`, `ASISTENTE_MAX_VUELTAS` (5), `ASISTENTE_TIEMPO_TOTAL_S` (180), `ASISTENTE_MAX_RESULTADO` (2500) y `ASISTENTE_PRESUPUESTO_RESULTADOS` (4000). Un `OLLAMA_URL` que no sea local enviaría los datos de la tienda fuera del equipo.

Si Ollama está apagado, falta el modelo o el MCP no está configurado, la ruta responde `503 ASISTENTE_NO_DISPONIBLE` y el resto de la API sigue; si la pregunta tarda más del tiempo máximo, `504 ASISTENTE_TIEMPO_AGOTADO`. Atiende una pregunta a la vez (también 503 si hay otra en curso; si el cliente se desconecta, sigue ocupado hasta terminar o agotar el tiempo). La primera pregunta tarda más porque Ollama carga el modelo. El modelo por defecto es `qwen2.5:3b` (ADR-08): en una laptop de 7,7 GB y solo CPU respondió en 27 a 104 s. `qwen3:4b` queda como alternativa con `OLLAMA_MODELO`, pero su variante Thinking (2507) ignora `think: false`, razona en voz alta y sin GPU es muy lenta (2 a 3 tokens por segundo: la mayoría de las preguntas superaron los 300 s); `OLLAMA_MODELO` permite usar cualquier otro modelo con soporte de herramientas. El modelo se descarga de la memoria 2 minutos después de la última pregunta; para liberarlo ya: `ollama stop qwen3:4b`.

Pruebas del agente (modelo y MCP falsos con guion; no necesitan Ollama; las de la ruta usan `TEST_DATABASE_URL`):

```powershell
cd backend
uv run python -m pytest tests/test_asistente_ciclo.py tests/test_asistente_api.py tests/test_asistente_mcp.py tests/test_asistente_ollama.py -rs
```

La prueba contra Ollama real está marcada `ollama` y se omite salvo que lo pidas, con una base de pruebas con datos de jeans y su `MCP_DATABASE_URL` de solo lectura: `$env:PERCHA_PRUEBA_OLLAMA = "1"; uv run python -m pytest tests/test_asistente_ollama.py -m ollama -s` (imprime por pregunta el tiempo, las herramientas con sus argumentos y la respuesta).

## Integración continua

`.github/workflows/ci.yml` corre en cada pull request y en cada push a `main`: el backend con PostgreSQL 17 de servicio (Ruff, migraciones y pytest; instala también la venv de `mcp_server` para la prueba que lanza el MCP real), el servidor MCP (Ruff y pytest, con PostgreSQL 17 y creación del rol de pruebas) y el frontend (ESLint, Vitest y build).
