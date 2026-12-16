# Arquitectura de Percha

**Estado:** esta arquitectura es **la misma que la original** ([`docs/arquitectura-original.jpg`](../docs/arquitectura-original.jpg)).
No hay diferencias de componentes ni de flujos. Las únicas precisiones son las marcadas **[Propuesta]**
(dónde vive el código, qué pasa si un servicio está apagado, HTTP en `localhost`). Cualquier cambio futuro se
anota en [`docs/decisions.md`](../docs/decisions.md) y se refleja aquí.

## 1. Diagrama

```mermaid
flowchart TD
    admin(["Administrador"])
    vend(["Vendedor"])
    web["Aplicación web<br/>React"]
    api["API Backend<br/>Python · FastAPI · JWT"]
    db[("Base de datos<br/>PostgreSQL")]
    n8n["n8n<br/>Automatización: alerta de stock bajo"]
    notif["Notificación<br/>Correo"]
    agente["Agente de IA<br/>Ollama · qwen2.5:3b · cliente MCP"]
    mcp["Servidor MCP<br/>Python · uv · solo lectura"]

    admin -- "HTTPS (HTTP en localhost)" --> web
    vend -- "HTTPS (HTTP en localhost)" --> web
    web -- "API REST (JSON)" --> api
    api -- "SQL (ORM)" --> db
    api -- "Webhook: stock bajo" --> n8n
    n8n --> notif
    api -- "Pregunta del admin" --> agente
    agente -- "Protocolo MCP" --> mcp
    mcp -- "Solo lectura" --> db
```

## 2. Componentes y responsabilidades

| Componente | Tecnología | Responsabilidad | Módulos |
|---|---|---|---|
| Aplicación web | React (Vite, JavaScript) **[Propuesta]** | Inicio de sesión por rol, catálogo y variantes, punto de venta, devoluciones, inventario y compras, reportes, chat con el asistente. Solo muestra y envía datos: **no calcula** totales ni decide permisos. | M1 a M8 (interfaz) |
| API Backend | Python, FastAPI, JWT | Autenticación y permisos por rol, todas las reglas de negocio (en `services/`) **[Propuesta]**, cálculo de ventas, control de stock, movimientos, reportes, webhook de alerta y endpoint de chat. | M1 a M7, entrada de M8 |
| Base de datos | PostgreSQL 17, acceso mediante ORM (SQLAlchemy 2, Alembic **[Propuesta]**) | Fuente única de verdad; garantiza integridad con claves, `UNIQUE` y `CHECK` (ver [`data-model.md`](data-model.md)). | Todos |
| n8n | n8n | Recibe el webhook de stock bajo y avisa al administrador. No lee ni escribe en la base. | M7 |
| Notificación | Correo (decisión de César; el diagrama permitía Telegram o correo). La credencial SMTP vive solo en n8n, nunca en el repositorio. | Aviso al administrador. | M7 |
| Agente de IA | Ollama con `qwen2.5:3b` (por defecto, `OLLAMA_MODELO`; el diagrama original decía `qwen3:4b`, ADR-08), cliente MCP. **[Propuesta]** código en `backend/app/agent/` | Convierte la pregunta del administrador en llamadas a herramientas MCP. La respuesta la escribe el backend con esos datos (ADR-09). | M8 |
| Servidor MCP | Python y uv, proceso aparte (`mcp_server/`, SDK oficial `mcp`, transporte stdio) | Expone `consultar_stock`, `stock_bajo`, `ventas_por_periodo`, `mas_vendidos` y `valor_inventario`. Se conecta con un usuario de PostgreSQL de solo lectura **[Propuesta]** sin acceso a `usuarios`. | M8 |

Reglas de la arquitectura:

- Solo el backend escribe en la base de datos. El servidor MCP solo lee (RN-25).
- Los permisos los controla el backend en cada ruta, no solo la interfaz (RN-02).
- **[Propuesta]** Si n8n u Ollama están apagados, las ventas y el resto del sistema siguen funcionando; el fallo queda registrado y visible (RN-23, RN-26).
- Los datos que llegan al agente desde la base (nombres, motivos, notas) se tratan como **no confiables** (RN-26).
- Despliegue de la demo: todo en la laptop de César, HTTP en `localhost` **[Propuesta]** (ADR-05).

## 3. Flujos principales

### 3.1 Venta con promoción e ITBMS (M4, M5, M6)

```mermaid
sequenceDiagram
    actor V as Vendedor
    participant W as Aplicación web
    participant A as API Backend
    participant D as PostgreSQL
    participant N as n8n
    V->>W: Agrega artículos (SKU o nombre)
    W->>A: POST /api/ventas/calcular
    A-->>W: Totales calculados por el backend
    V->>W: Confirma la venta
    W->>A: POST /api/ventas (variante_id, cantidad)
    A->>D: Transacción: bloquea variantes, valida stock
    A->>D: Busca promociones vigentes y elige la mejor (RN-17, RN-18)
    A->>D: Calcula con Decimal (RN-12, RN-19) y guarda venta y detalle con precio, costo y descuento congelados (RN-13)
    A->>D: Descuenta stock y crea un movimiento por artículo (RN-20)
    A->>D: Evalúa alertas de stock bajo (RN-23)
    D-->>A: Commit (o rollback total si algo falla)
    A-->>W: 201 con la venta
    A--)N: Webhook, si hubo alerta nueva (fuera de la transacción)
```

Si falta stock en cualquier artículo: `409 STOCK_INSUFICIENTE` y no se guarda nada (RN-11).

### 3.2 Alerta de stock bajo (M7)

1. Una operación (venta, ajuste, compra, devolución o cambio de `stock_minimo`) termina y deja una variante con `stock <= stock_minimo`.
2. Si no existe una alerta abierta para esa variante, se inserta en `alertas_stock` con `estado_envio = 'pendiente'` dentro de la misma transacción.
3. Tras el commit, un hilo aparte del backend (con su propia sesión; la respuesta de la venta no lo espera) envía el webhook a n8n con un tiempo límite corto y sin seguir redirecciones. Éxito: `enviada`. Fallo (n8n apagado, lento, error HTTP o `N8N_WEBHOOK_URL` sin configurar): `fallida` con un error breve; la venta ya está completa (RN-23). Si el proceso muere antes de terminar, la alerta queda `pendiente`, abierta y visible; al arrancar, las `pendiente` de más de 2 minutos pasan a `fallida` ("envío interrumpido"). `enviada` significa que n8n aceptó el webhook (responde antes de enviar el correo), no que el correo llegó.
4. n8n notifica al administrador por correo.
5. Cuando el stock supera `stock_minimo`, la alerta se cierra (`repuesta_en`); solo entonces puede emitirse otra.

### 3.3 Pregunta al asistente de IA (M8)

1. El administrador escribe en el chat; la web llama `POST /api/asistente/consultas`.
2. El backend (solo rol administrador) pasa la pregunta al agente.
3. El agente elige herramientas MCP (por ejemplo `mas_vendidos` con categoría "jeans", período del mes, agrupado por talla).
4. El servidor MCP consulta PostgreSQL con su usuario de solo lectura y devuelve los datos.
5. El backend escribe la respuesta con esos datos, con una plantilla por herramienta; el modelo no redacta (ADR-09). Si Ollama o el MCP no responden, el backend devuelve `503 ASISTENTE_NO_DISPONIBLE` y el resto del sistema sigue. Si pasa el tiempo máximo, `504 ASISTENTE_TIEMPO_AGOTADO`. El backend lanza el MCP como proceso hijo por stdio (con su propia venv y solo `MCP_DATABASE_URL` en el entorno), lo cierra al terminar y atiende una pregunta a la vez; el detalle está en `api.md`, sección 11.

## 4. Diferencias con el diagrama original

Ninguna en componentes ni flujos; una en tecnología: el modelo por defecto de Ollama es `qwen2.5:3b` en lugar de `qwen3:4b` (decisión de César, ADR-08). Detalles que el diagrama no muestra y que aquí se precisan:
el canal de aviso fijado en correo (el diagrama permitía Telegram o correo), HTTP en `localhost` en la demo (el diagrama indica HTTPS), la ubicación del código del agente y el usuario de
solo lectura del MCP.
