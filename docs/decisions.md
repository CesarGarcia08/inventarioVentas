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
