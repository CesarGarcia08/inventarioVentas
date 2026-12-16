# Decisiones de arquitectura (ADR)

Cada decisión indica su origen. Las marcadas **[Propuesta]** no estaban en lo enviado al profesor y se pueden cambiar.

## ADR-01. Stack tomado del diagrama original

- **Estado:** aceptada.
- **Contexto:** el diagrama aprobado define React, FastAPI con JWT, PostgreSQL mediante ORM, n8n, Ollama `qwen3:4b` como cliente MCP y servidor MCP en Python con uv.
- **Decisión:** se construye exactamente ese stack. Los detalles que el diagrama no fija son **[Propuesta]**: SQLAlchemy 2 y Alembic, Vite con JavaScript, Argon2 (`pwdlib`), uv para el backend, pytest, Ruff, Vitest y GitHub Actions.
- **Consecuencias:** la arquitectura final es igual a la original (`specs/architecture.md`).

## ADR-02. Tablas adicionales a las del diagrama **[Propuesta]**

- **Estado:** aceptada.
- **Contexto:** el diagrama lista nueve tablas; los módulos aprobados necesitan categorías, detalle de compras, devoluciones y control de alertas.
- **Decisión:** se agregan `categorias`, `detalle_compra`, `devoluciones`, `detalle_devolucion` y `alertas_stock`.
- **Consecuencias:** `alertas_stock` permite no repetir la alerta hasta reponer; `devoluciones` permite devolución parcial con reembolso. Ver `specs/data-model.md`.

## ADR-03. Usuario de base de datos de solo lectura para el MCP **[Propuesta]**

- **Estado:** aceptada.
- **Contexto:** el diagrama marca "Solo lectura" entre el servidor MCP y la base. Un agente de IA expuesto a texto no confiable no debe poder escribir ni leer credenciales.
- **Decisión:** el MCP usa un rol de PostgreSQL con solo `SELECT` y sin acceso a `usuarios`; la protección la aplica la base, no el código.
- **Consecuencias:** un intento de escritura falla en la base. Si una herramienta nueva necesita una tabla, hay que dar permiso explícito.
- **Aplicación (issue #12):** el rol `mcp_lector` lo crea `mcp_server/sql/crear_rol_mcp_lector.sql`, un script idempotente sin contraseña que ejecuta un administrador de PostgreSQL; concede `SELECT` tabla por tabla (nunca `ALL TABLES`, que expondría `usuarios`). La clave se asigna aparte y vive solo en `MCP_DATABASE_URL`. Además, el servidor MCP se niega a arrancar si su conexión es superusuario, puede escribir, crear objetos, usar secuencias o leer `usuarios` (incluso por columna), y abre sesiones de solo lectura como segunda capa. `TEMP` viene de `PUBLIC` y no se revoca: limitación aceptada.

## ADR-04. Descuentos solo mediante promociones del administrador

- **Estado:** aceptada. Decisión de César, 13/12/2026.
- **Contexto:** el vendedor podría escribir descuentos a mano y vender bajo el costo.
- **Decisión:** solo el administrador crea descuentos, como promociones; el vendedor solo aplica las vigentes y la API rechaza campos de precio o descuento en la venta.
- **Consecuencias:** el piso de costo se controla en un solo lugar (RN-19) y el historial de descuentos es auditable.

## ADR-05. HTTP en localhost para la demo **[Propuesta]**

- **Estado:** aceptada.
- **Contexto:** el diagrama indica HTTPS, pero la demo corre toda en la laptop de César.
- **Decisión:** en la demo se usa HTTP en `localhost`; HTTPS aplica si se despliega.
- **Consecuencias:** no se gestionan certificados para la demo; el diagrama original se mantiene.

## ADR-06. Solo se devuelven prendas en buen estado

- **Estado:** aceptada. Decisión de César, 13/12/2026.
- **Contexto:** la propuesta inicial reembolsaba también las prendas dañadas y las sacaba del stock con un segundo movimiento.
- **Decisión:** una prenda dañada no se acepta ni se reembolsa, porque pudo dañarla el cliente (RN-16).
- **Consecuencias:** cada devolución genera un solo movimiento por artículo. El sistema no contempla devoluciones por defecto de fábrica.

## ADR-07. Cliente MCP en el backend y dependencias del asistente

- **Estado:** aceptada (issue #13).
- **Contexto:** el agente debe usar el servidor MCP por stdio. Escribir a mano el protocolo JSON-RPC (inicio, lista de herramientas, errores, cierre del proceso) sería más código frágil que usar el SDK.
- **Decisión:** el backend agrega `mcp>=2,<3` (el mismo SDK oficial que ya usa `mcp_server/`, con la versión fijada por `uv.lock`) como cliente, y pasa `httpx2` de dependencia de desarrollo a normal: `mcp` lo exige y el cliente de Ollama lo usa. Eso trae transitivamente `anyio`, `pydantic` y poco más; no se agregó ninguna librería de Ollama ni de agentes.
- **Consecuencias:** el backend queda con 2 dependencias directas nuevas. El MCP se lanza como proceso hijo con la venv de `mcp_server/` (`python -m percha_mcp`); `mcp_server` lee por su cuenta el `.env` de la raíz (donde están `DATABASE_URL` y `JWT_SECRET`) pero los ignora y no los usa. Un solo uso simultáneo del agente.

## ADR-08. Modelo por defecto del asistente: `qwen2.5:3b`

- **Estado:** aceptada. Decisión de César, 15/12/2026.
- **Contexto:** la laptop de la demo tiene 7,7 GB de RAM y solo CPU (i5-1235U). El diagrama original y `PROYECTO.md` nombran `qwen3:4b`. En la prueba real del issue #13, hecha por el orquestador con API, MCP y Ollama 0.40.22 reales y un límite de 300 s: el `qwen3:4b` instalado es la variante Thinking 2507, ignora `think: false`, razona en `content` (cierra con `</think>`) y genera 2 a 3 tokens por segundo; 3 de 4 preguntas útiles dieron 504 a los 300 s y la otra tardó 252 s. Con `qwen2.5:3b` las 4 respondieron bien, en 104, 35, 84 y 27 s. Con ambos modelos los dos ataques de prueba quedaron sin herramientas y con el stock intacto (en 12 y 11 s con `qwen2.5:3b`).
- **Decisión:** el valor por defecto de `OLLAMA_MODELO` es `qwen2.5:3b`. `qwen3:4b` queda como alternativa, con la advertencia de la variante Thinking (lenta sin GPU, ignora `think: false`). Se mantienen `think: false` y la limpieza de `<think>`, que con `qwen2.5:3b` no dan error.
- **Consecuencias:** menos memoria (2,2 frente a 3,2 GB según Ollama). Solo hubo una ronda de prueba con pocos datos, así que la calidad con datos reales y con más preguntas no está medida. `OLLAMA_MODELO` permite volver a `qwen3:4b` u otro modelo con soporte de herramientas sin cambiar código. `PROYECTO.md` y el diagrama original siguen nombrando `qwen3:4b`; esta decisión es la diferencia documentada.

## ADR-09. El backend escribe la respuesta del asistente, no el modelo

- **Estado:** aceptada (issue #46). Decisión de César, 15/12/2026.
- **Contexto:** `qwen2.5:3b` elige bien la consulta pero falla al sumar, contar o copiar: dijo 23 jeans talla 32 cuando había 79, 5 prendas con stock bajo cuando eran 6, y llamó neto al total bruto. Los datos del MCP eran correctos.
- **Decisión:** el modelo solo elige las herramientas y sus argumentos. La respuesta la escribe `backend/app/agent/redaccion.py`, con una plantilla por herramienta y los datos devueltos. `consultar_stock` y `stock_bajo` devuelven además `unidades`, sumadas en la base.
- **Alternativas:** un modelo más grande (no cabe en la memoria del equipo, ADR-08) o pedirle más cuidado en el prompt (no lo garantiza).
- **Consecuencias:** las cifras siempre son las de la base y se ahorra la vuelta en que el modelo redactaba. El texto es menos conversado y no hace cálculos que ninguna consulta traiga, como la diferencia entre dos meses: muestra ambos. El modelo aún puede elegir mal la consulta; por eso la respuesta dice qué consultó. Reemplaza lo que ADR-08 decía sobre limpiar `<think>`: ese texto ya no se entrega.
