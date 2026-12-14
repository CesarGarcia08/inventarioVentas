# Proyecto Final: Inventario y ventas para una tienda de ropa

| | |
|---|---|
| **Curso** | Tópicos Especiales II, 1GS-241, II semestre 2026 (UTP, FISC) |
| **Profesor** | Regis Rivera |
| **Director del proyecto** | César García |
| **Entrega** | **Miércoles 16 de diciembre de 2026, máximo 5:30 PM**, en la asignación "Proyecto Final" de MS Teams |
| **Presentación** | 16 de diciembre, 6:30 PM a 8:30 PM, salón 3-320 |
| **Repositorio** | `CesarGarcia08/inventarioVentas` (público) |

> Este documento es el punto de partida. De aquí salen las specs, los issues y las tareas de cada agente.
> Las fuentes son el enunciado del curso, los módulos aprobados por el profesor el 25/11/2026, el diagrama
> [`docs/arquitectura-original.jpg`](docs/arquitectura-original.jpg) y el problema y outcome de [`specs/outcome.md`](specs/outcome.md).
> Lo marcado como **[Propuesta]** es una recomendación técnica: no viene del profesor y se puede cambiar.

## 1. Problema y outcome

La tienda controla productos, tallas, colores y ventas a mano. Por eso no sabe qué le queda, vende prendas que
ya no tiene, se equivoca en descuentos e ITBMS y no tiene registro de quién movió el inventario.

**Outcome:** que la tienda controle en un solo lugar su inventario exacto por talla y color, y pueda vender,
reponer y decidir con datos al día, sin hacer cálculos a mano.

El detalle y los criterios de éxito están en [`specs/outcome.md`](specs/outcome.md).

## 2. Alcance aprobado por el profesor

Módulos **aprobados por el profesor** el 25/11/2026.

| # | Módulo | Qué incluye |
|---|---|---|
| M1 | Usuarios y roles | Inicio de sesión. El vendedor registra ventas y devoluciones; el administrador gestiona productos, inventario y reportes. |
| M2 | Catálogo y variantes | Productos con categoría, precio de costo y de venta. Variantes por talla y color con SKU, stock y stock mínimo. Activar y desactivar productos. |
| M3 | Proveedores y entradas | Registro de proveedores y de las compras que entran al inventario por variante. |
| M4 | Ventas | Varios artículos por venta; subtotal, descuentos, ITBMS y total. No permite vender sin stock y lo descuenta automáticamente. |
| M5 | Promociones | Descuentos por temporada o por categoría, sin que el precio quede por debajo del costo. |
| M6 | Movimientos de inventario | Historial de entradas, ventas, devoluciones y ajustes (prenda dañada o extraviada), con motivo y usuario. |
| M7 | Alertas y reportes | Aviso de stock bajo por variante vía n8n. Ventas por día, productos y tallas más vendidas, valor del inventario. |
| M8 | Consultas con IA | Servidor MCP que expone consultas de inventario y ventas para que un agente de IA las responda. |

**Fuera de alcance [Propuesta]:** tienda en línea para clientes, pagos reales, facturación electrónica, varias sucursales
y aplicación móvil.

## 3. Lo que hay que entregar

| Pide el enunciado | Dónde quedará |
|---|---|
| Repositorio Git con uso de branches | GitHub, una rama por issue |
| Issues | GitHub Issues (sección 10) |
| Commits identificables (humano, agente) | Convención de la sección 9 |
| PRs (humano y/o agente) | Un PR por issue, con `Closes #N` |
| Pruebas automatizadas y unitarias | `tests/` y GitHub Actions |
| Historial de cambios | `CHANGELOG.md` |
| Modelo de datos | `specs/data-model.md` |
| Diagrama de arquitectura | Original en `docs/arquitectura-original.jpg`; final en `specs/architecture.md` |
| README | `README.md` |
| AI Development Log | `docs/ai-log.md` |
| Specs | `specs/`: outcome, architecture, business-rules, api, acceptance-criteria |
| Presentación: máx. 5 láminas y 4 minutos, más demo | `docs/presentacion/` |

**Nota final** = 40 % (repo, issues, commits, specs, aplicación, temas aplicados) + 60 % (presentación y
respuestas a dudas). Como el 60 % depende de explicar el proyecto, César debe entender cada decisión: ningún
PR se integra sin que la haya leído.

## 4. Stack técnico

| Capa | Tecnología | Origen |
|---|---|---|
| Interfaz | React | Diagrama original |
| Backend | Python, FastAPI, JWT | Diagrama original |
| Base de datos | PostgreSQL mediante ORM | Diagrama original |
| Automatización | n8n, con aviso por Telegram o correo | Diagrama original |
| Agente de IA | Ollama con `qwen3:4b`, cliente MCP | Diagrama original |
| Servidor MCP | Python y uv, solo lectura | Diagrama original |
| ORM y migraciones | SQLAlchemy 2 y Alembic | **[Propuesta]** Ya usados en el Proyecto 2 |
| Herramienta de React | Vite, con JavaScript | **[Propuesta]** Arranque rápido |
| Contraseñas | Argon2 (`pwdlib`) | **[Propuesta]** Nunca en texto plano |
| Calidad | pytest, Ruff, Vitest, GitHub Actions | **[Propuesta]** Las pruebas usan PostgreSQL, no otra base |

## 5. Arquitectura de alto nivel

![Arquitectura original](docs/arquitectura-original.jpg)

Es la arquitectura original y la que se va a construir. Los cambios se anotarán en `docs/decisions.md` y el
diagrama final quedará en `specs/architecture.md`, porque la presentación pide mostrar ambos.

- Las reglas de negocio viven en los servicios del backend, no en las rutas ni en React.
- El chat con el asistente de IA es para el **administrador**.
- El servidor MCP se conecta a PostgreSQL con un usuario propio que **solo puede leer** y no accede a la tabla
  de usuarios. Expone `consultar_stock`, `stock_bajo`, `ventas_por_periodo`, `mas_vendidos` y `valor_inventario`.
- Si n8n u Ollama están apagados, las ventas siguen funcionando y el fallo queda registrado y visible.
- El diagrama indica HTTPS. En la demo local se usa HTTP en `localhost`; HTTPS aplica si se despliega.

## 6. Modelo de datos inicial

El diagrama define `usuarios`, `productos`, `variantes`, `proveedores`, `compras`, `ventas`, `detalle_venta`,
`promociones` y `movimientos_inventario`. **[Propuesta]** Se agregan `categorias`, `detalle_compra`,
`devoluciones`, `detalle_devolucion` y `alertas_stock`, necesarias para los módulos aprobados.

```mermaid
erDiagram
    usuarios ||--o{ ventas : registra
    usuarios ||--o{ movimientos_inventario : realiza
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
    variantes ||--o{ alertas_stock : genera
```

Todo el dinero se maneja con `Decimal` y `NUMERIC`, nunca con `float`.

## 7. Reglas de negocio principales

1. El SKU es único, y no se repite la combinación producto + talla + color.
2. El stock nunca es negativo.
3. Una venta es atómica: si un artículo no tiene stock, no se guarda nada.
4. Todo cambio de stock genera un movimiento con tipo, cantidad, motivo, usuario y fecha. El stock de una
   variante siempre es igual a la suma de sus movimientos.
5. Ningún descuento deja el precio, antes de ITBMS, por debajo del costo.
6. **[Propuesta]** Orden de cálculo: subtotal → descuentos → ITBMS (7 %) → total, con redondeo comercial a 2 decimales.
7. **[Propuesta]** Si aplican varias promociones a un artículo se usa la mejor; no se acumulan.
8. La venta guarda el precio, el costo y el descuento del momento; cambiar el catálogo no altera el historial.
9. No se puede devolver más de lo vendido. **[Propuesta]** Una prenda devuelta en mal estado no regresa al stock vendible.
10. Un producto desactivado no se vende, pero conserva su historial.
11. **[Propuesta]** La alerta se emite cuando el stock baja al mínimo o menos, y no se repite hasta que se reponga.
12. El vendedor no puede ver costos, reportes ni ajustes de inventario. **[Propuesta: lo de ocultar costos]**

## 8. Temas del curso aplicados

Según las guías de laboratorio disponibles en el equipo. Faltan las guías 1, 2, 5, 10 y 13, por confirmar.

| Lab | Tema | Uso en el proyecto |
|---|---|---|
| 3 | Editor con IA y revisión de diffs | VS Code abierto para revisar cada cambio |
| 7 | Servidor MCP | M8: herramientas de consulta de solo lectura |
| 8 | Agentes y ciclo de herramientas | M8: el agente decide qué consulta ejecutar |
| 9 | Skills | `.claude/skills/` con el flujo de trabajo y las reglas del proyecto |
| 11 | Prompt injection | Datos tratados como no confiables, permisos mínimos y pruebas de ataque |
| 12 | Agente cloud | Opcional: delegar un issue pequeño a un agente en la nube |
| 14 | n8n | M7: flujo de alerta de stock bajo |
| 16 | Multiagentes, PR y CI | Forma de trabajo de todo el proyecto |
| 4, 6, 15 | Web Builder, RAG, Jev | No están en el alcance aprobado. RAG sería el primer extra si sobra tiempo. |

## 9. Forma de trabajo

### Equipo de agentes

César es el director del proyecto: define prioridades, revisa y aprueba. Claude Code orquesta y reparte el trabajo.

| Agente | Responsabilidad |
|---|---|
| Orquestador | Divide el trabajo, asigna issues, integra resultados e informa a César |
| Analista | Specs, reglas de negocio y criterios de aceptación |
| Backend | Modelos, migraciones, servicios y API |
| Frontend | Interfaz en React, usabilidad y accesibilidad |
| IA e integraciones | Servidor MCP, agente con Ollama y flujo de n8n |
| QA | Pruebas unitarias, de integración y de aceptación |
| Revisor | Revisa cada PR contra las specs; no escribe el código que revisa |

### Ciclo de cada issue

1. Crear el issue con objetivo, alcance, criterios de aceptación y dependencias.
2. Crear la rama desde `main`: `feature/<n>-descripcion`, `fix/<n>-descripcion` o `docs/<n>-descripcion`.
3. Actualizar la spec si cambia el comportamiento, y luego programar con sus pruebas.
4. Registrar el trabajo con IA en `docs/ai-log.md`.
5. Abrir el PR con `Closes #<n>` y el resultado real de las pruebas.
6. El agente Revisor comenta, se corrige y **César aprueba el merge**.

Los issues sin dependencias entre sí se trabajan en paralelo, cada uno en su propio `git worktree`.

### Commits

- Formato: `feat: registrar venta con varios artículos (#7)`. Tipos: `feat`, `fix`, `test`, `docs`, `chore`.
- Los commits hechos por un agente llevan `Co-Authored-By` con el modelo; los de César no.
- Documentación, tablas, rutas y herramientas MCP en español, igual que en el diagrama original.
- Nunca se suben secretos, archivos `.env` ni bases de datos locales.

## 10. Backlog inicial

| # | Issue | Módulo | Agente | Depende de |
|---|---|---|---|---|
| 1 | Base del proyecto, herramientas y CI | - | Backend | - |
| 2 | Specs iniciales | Todos | Analista | - |
| 3 | Base de datos, usuarios, sesión y roles | M1 | Backend | 1, 2 |
| 4 | Catálogo, categorías y variantes | M2 | Backend | 3 |
| 5 | Movimientos y ajustes de inventario | M6 | Backend | 4 |
| 6 | Proveedores y entradas | M3 | Backend | 5 |
| 7 | Ventas con ITBMS y control de stock | M4 | Backend | 5 |
| 8 | Promociones con límite de costo | M5 | Backend | 7 |
| 9 | Devoluciones | M4, M6 | Backend | 7 |
| 10 | Reportes | M7 | Backend | 7, 9 |
| 11 | Alertas de stock bajo con n8n | M7 | IA e integraciones | 5 |
| 12 | Servidor MCP de consultas | M8 | IA e integraciones | 10 |
| 13 | Agente de consultas y defensas contra prompt injection | M8 | IA e integraciones | 12 |
| 14 | Interfaz: sesión, catálogo e inventario | M1, M2, M3, M6 | Frontend | 4, 5, 6 |
| 15 | Interfaz: ventas, devoluciones y promociones | M4, M5 | Frontend | 7, 8, 9 |
| 16 | Interfaz: reportes, alertas y consultas con IA | M7, M8 | Frontend | 10, 11, 13 |
| 17 | Datos de demostración y validación completa | Todos | QA | 14, 15, 16 |
| 18 | README, historial de cambios y presentación | - | Analista | 17 |

## 11. Calendario

| Día | Meta |
|---|---|
| Domingo 13 | Plan, repositorio e issues |
| Lunes 14 | Issues 1 a 11 |
| Martes 15 | Issues 12 a 17. **Sin funcionalidades nuevas después de esta noche.** |
| Miércoles 16 | Issue 18, ensayo de la demo y **entrega antes de las 3:00 PM**, con margen sobre las 5:30 PM |

**Si el tiempo aprieta,** se recorta detalle visual y gráficos, pero se mantienen los ocho módulos aprobados.

## 12. Estructura del repositorio

```text
inventarioVentas/
├── .claude/
│   ├── agents/             # Rol de cada agente
│   └── skills/             # Flujo de trabajo y reglas reutilizables
├── .github/workflows/      # CI: pruebas y análisis de código
├── automations/n8n/        # Flujo de stock bajo, sin credenciales
├── backend/
│   ├── app/
│   │   ├── api/            # Rutas HTTP
│   │   ├── models/         # Tablas
│   │   ├── schemas/        # Validación de entrada y salida
│   │   ├── services/       # Reglas de negocio
│   │   └── agent/          # Agente de IA, cliente MCP
│   ├── migrations/
│   ├── tests/
│   └── pyproject.toml
├── frontend/               # Aplicación React
├── mcp_server/             # Servidor MCP de solo lectura
├── docs/
│   ├── arquitectura-original.jpg
│   ├── ai-log.md
│   ├── decisions.md
│   └── presentacion/
├── specs/
│   ├── outcome.md
│   ├── architecture.md
│   ├── business-rules.md
│   ├── data-model.md
│   ├── api.md
│   └── acceptance-criteria.md
├── AGENTS.md
├── CHANGELOG.md
├── PROYECTO.md
└── README.md
```

## 13. Cuándo está terminado un issue

- [ ] Cumple sus criterios de aceptación.
- [ ] Tiene pruebas, y la suite completa y Ruff pasan.
- [ ] Las specs y el registro de IA están actualizados.
- [ ] El Revisor no dejó problemas abiertos.
- [ ] César entiende el cambio y aprobó el PR.

## 14. Decisiones

| Tema | Estado |
|---|---|
| Arquitectura y stack | Definidos por el diagrama original |
| Repositorio | `inventarioVentas`, público |
| Canal del aviso de n8n | Pendiente: el diagrama permite Telegram o correo. **[Propuesta]** Telegram |
| Instalación de PostgreSQL | Pendiente: no está instalado en el equipo de desarrollo |
| Nombre de la tienda | Pendiente |
