# Percha: inventario y ventas para una tienda de ropa

| | |
|---|---|
| **Proyecto** | Proyecto final. "Percha" es el nombre de la tienda ficticia **[Propuesta]**|
| **Curso** | Tópicos Especiales II, 1GS-241, II semestre 2026 (UTP, FISC) |
| **Profesor** | Regis Rivera |
| **Director del proyecto** | César García |
| **Repositorio** | `CesarGarcia08/inventarioVentas` (público) |

> Este documento es el punto de partida. De aquí salen las specs, los issues y las tareas de cada agente.
> Las fuentes son el enunciado del curso, los módulos aprobados por el profesor el 25/11/2026, el diagrama
> [`docs/arquitectura-original.jpg`](docs/arquitectura-original.jpg) y el problema y outcome de [`specs/outcome.md`](specs/outcome.md).
> Lo marcado como **[Propuesta]** no estaba en lo enviado al profesor: es una decisión nuestra y se puede cambiar.

## 1. Problema y outcome

La tienda controla productos, tallas, colores y ventas a mano. Por eso no sabe qué le queda, vende prendas que
ya no tiene, se equivoca en descuentos e ITBMS y no tiene registro de quién movió el inventario.

**Outcome:** que la tienda controle en un solo lugar su inventario exacto por talla y color, y pueda vender,
reponer y decidir con datos al día, sin hacer cálculos a mano.

El detalle está en [`specs/outcome.md`](specs/outcome.md). Así se comprobará cada criterio de éxito:

| Criterio de éxito | Cómo se comprueba |
|---|---|
| Ninguna venta de variantes sin stock | Pruebas de venta sin stock y de dos ventas simultáneas de la última unidad |
| El stock coincide con el conteo físico | Ajuste por conteo físico, y prueba de que el stock es la suma de los movimientos |
| La alerta llega en el momento en que ocurre | Prueba de que el webhook sale al llegar al mínimo, y demo con n8n |
| Reportes en segundos, no en horas | Cada reporte responde en menos de 3 segundos con los datos de demostración **[Propuesta]** |
| 100 % de los movimientos con usuario y motivo | Campos obligatorios en la base de datos y prueba de rechazo si faltan |

## 2. Alcance aprobado por el profesor

Módulos **aprobados por el profesor** el 25/11/2026. M8 es el punto 9 del mensaje original, que saltaba del 7 al 9.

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

### Permisos por rol

| Acción | Administrador | Vendedor |
|---|---|---|
| Registrar ventas y devoluciones | Sí **[Propuesta]** | Sí |
| Consultar catálogo, precio de venta y stock | Sí | Sí **[Propuesta]**, lo necesita para vender |
| Gestionar productos y variantes | Sí | No |
| Gestionar proveedores y compras | Sí | No |
| Crear descuentos y promociones | Sí | No |
| Aplicar en una venta las promociones vigentes | Sí | Sí |
| Ver todas las ventas, sin costos | Sí | Sí (decisión de César, 13/12/2026) |
| Ajustar inventario y ver movimientos | Sí | No |
| Ver reportes | Sí | No |
| Preguntar al asistente de IA | Sí | No |
| Ver el costo de compra | Sí | No (decisión de César, 13/12/2026) |

**Fuera de alcance [Propuesta]:** tienda en línea para clientes, pagos reales, facturación electrónica, varias sucursales
y aplicación móvil.

## 3. Lo que hay que entregar

| Pide el enunciado | Dónde quedará |
|---|---|
| Repositorio Git con uso de branches | GitHub, una rama por issue |
| Issues | GitHub Issues (sección 10) |
| Commits identificables (humano, agente) | Convención de la sección 9 |
| PRs (humano y/o agente) | Un PR por issue, con `Closes #N` |
| Pruebas automatizadas y unitarias | `backend/tests/`, `mcp_server/tests/`, pruebas de `frontend/` y GitHub Actions |
| Historial de cambios | `CHANGELOG.md` |
| Modelo de datos | `specs/data-model.md` |
| Diagrama de arquitectura | Original en `docs/arquitectura-original.jpg`; final en `specs/architecture.md` |
| README | `README.md` |
| AI Development Log | `docs/ai-log.md` |
| Specs | `specs/`: outcome, architecture, business-rules, api, acceptance-criteria |
| Presentación | `docs/presentacion/` |

**La presentación** dura máximo 4 minutos, tiene máximo 5 láminas y debe incluir:

- La arquitectura original, y la final si hubo cambios.
- 4 elementos de la lista "Entregar", a elección de César.
- El AI Development Log.
- Una demo del sistema y las respuestas a las dudas.

**Ciclo sugerido por el enunciado:** idea, descubrimiento y requerimientos (`outcome.md` y este plan), backlog
(issues), UX/UI (bocetos del agente Frontend al inicio del issue #14), arquitectura (specs), desarrollo, code review (advisor), testing
(pruebas y CI), deployment (ejecución local documentada), feedback y mejoras (revisión de César en cada PR).

**Nota final** = 40 % (repo, issues, commits, specs, aplicación, temas aplicados) + 60 % (presentación y
respuestas a dudas). Como el 60 % depende de explicar el proyecto, César debe entender cada decisión: cada
PR lleva un resumen claro que debe leer antes de la presentación.

## 4. Stack técnico

| Capa | Tecnología | Origen |
|---|---|---|
| Interfaz | React | Diagrama original |
| Backend | Python, FastAPI, JWT | Diagrama original |
| Base de datos | PostgreSQL mediante ORM | Diagrama original |
| Automatización | n8n, con aviso por correo | Diagrama original |
| Agente de IA | Ollama con `qwen3:4b`, cliente MCP | Diagrama original |
| Servidor MCP | Python y uv, solo lectura | Diagrama original |
| Entorno del backend | uv | **[Propuesta]** La misma herramienta que el servidor MCP |
| ORM y migraciones | SQLAlchemy 2 y Alembic | **[Propuesta]** Ya usados en el Proyecto 2 |
| Herramienta de React | Vite, con JavaScript | **[Propuesta]** Arranque rápido |
| Contraseñas | Argon2 (`pwdlib`) | **[Propuesta]** Nunca en texto plano |
| Calidad | pytest, Ruff, Vitest, Playwright, GitHub Actions | **[Propuesta]** Las pruebas usan PostgreSQL, no otra base |

## 5. Arquitectura de alto nivel

![Arquitectura original](docs/arquitectura-original.jpg)

Es la arquitectura original y la que se va a construir. Los cambios se anotarán en `docs/decisions.md` y el
diagrama final quedará en `specs/architecture.md`.

- **[Propuesta]** Las reglas de negocio viven en los servicios del backend, no en las rutas ni en React.
- El chat con el asistente de IA es para el **administrador**.
- El agente de IA es un componente separado en el diagrama. **[Propuesta]** Su código vive dentro del backend, en
  `backend/app/agent/`, y el servidor MCP corre como proceso aparte.
- El servidor MCP es de **solo lectura**. **[Propuesta]** Usa un usuario propio de PostgreSQL que solo puede leer
  y no accede a la tabla `usuarios`. Expone `consultar_stock`, `stock_bajo`, `ventas_por_periodo`, `mas_vendidos` y `valor_inventario`.
- El agente debe poder responder *"¿Qué tallas de jeans se vendieron más este mes?"*, la pregunta de ejemplo del
  outcome. **[Propuesta]** Por eso `mas_vendidos` filtra por categoría y período, y agrupa por producto o por talla.
- **[Propuesta]** Si n8n u Ollama están apagados, las ventas siguen funcionando y el fallo queda registrado y visible.
- El diagrama indica HTTPS. En la demo local se usa HTTP en `localhost`; HTTPS aplica si se despliega.

## 6. Modelo de datos inicial

El diagrama define `usuarios`, `productos`, `variantes`, `proveedores`, `compras`, `ventas`, `detalle_venta`,
`promociones` y `movimientos_inventario`. **[Propuesta]** Se agregan `categorias`, `detalle_compra`,
`devoluciones`, `detalle_devolucion` y `alertas_stock`, necesarias para los módulos aprobados.

```mermaid
erDiagram
    usuarios ||--o{ ventas : registra
    usuarios ||--o{ movimientos_inventario : realiza
    usuarios ||--o{ devoluciones : registra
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

**[Propuesta]** Todo el dinero se maneja con `Decimal` y `NUMERIC`, nunca con `float`, y cada movimiento guarda la
venta, compra o devolución que lo originó.

## 7. Reglas de negocio principales

1. El SKU identifica a una sola variante. **[Propuesta]** No se repite la combinación producto + talla + color.
2. No se vende una variante sin stock. **[Propuesta]** El stock nunca es negativo.
3. **[Propuesta]** Una venta es atómica: si un artículo no tiene stock, no se guarda nada.
4. Toda entrada, venta, devolución o ajuste genera un movimiento con motivo y usuario. **[Propuesta]** El stock de
   una variante siempre es igual a la suma de sus movimientos.
5. **[Propuesta]** Una variante nueva empieza con stock 0 y su stock no se edita a mano. El inventario inicial entra
   como un movimiento con ese motivo.
6. Ningún descuento deja el precio por debajo del costo: se limita hasta el costo y la venta sigue (decisión de
   César, 13/12/2026). **[Propuesta]** Se compara el precio antes de ITBMS.
7. Solo el administrador define descuentos, mediante promociones. El vendedor solo aplica las vigentes y no escribe
   descuentos a mano (decisión de César, 13/12/2026).
8. **[Propuesta]** Orden de cálculo: subtotal → descuentos → ITBMS (7 %) → total, con redondeo comercial a 2 decimales.
9. **[Propuesta]** Si aplican varias promociones a un artículo se usa la mejor; no se acumulan.
10. **[Propuesta]** La venta guarda el precio, el costo y el descuento del momento; cambiar el catálogo no altera el historial.
11. **[Propuesta]** No se puede devolver más de lo vendido. Solo se devuelven prendas en buen estado: una prenda
    dañada no se acepta ni se reembolsa (decisión de César, 13/12/2026).
12. Un producto se puede desactivar. **[Propuesta]** Desactivado no se vende, pero conserva su historial.
13. La alerta se emite cuando la variante llega a su stock mínimo. **[Propuesta]** No se repite hasta que se reponga.
14. Cada rol solo accede a lo indicado en los permisos de la sección 2. **[Propuesta]** Lo controla el backend, no
    solo la interfaz.
15. **[Propuesta]** El conteo físico se registra como un ajuste por la diferencia, con su motivo.

## 8. Temas del curso aplicados

Temas confirmados con las guías y la lista de tareas del curso.

| Lab | Tema | Uso en el proyecto |
|---|---|---|
| 1, 2 | Autocompletado con IA en el IDE y desarrollo asistido por chat web | Base del curso; el proyecto usa su evolución: editor con IA, agente CLI y multiagentes |
| 3 | Editor con IA y revisión de diffs | VS Code abierto para revisar cada cambio |
| 5 | Ollama, IA local | M8: modelo `qwen3:4b` en el equipo |
| 7 | Servidor MCP | M8: herramientas de consulta de solo lectura |
| 8 | Agentes y ciclo de herramientas | M8: el agente decide qué consulta ejecutar |
| 9 | Skills | `.claude/skills/` con el flujo de trabajo y las reglas del proyecto |
| 10 | Agente CLI | Claude Code desde la terminal, como orquestador |
| 11 | Prompt injection | Datos tratados como no confiables, permisos mínimos y pruebas de ataque |
| 12 | Agente cloud | Opcional: delegar un issue pequeño a un agente en la nube |
| 13 | Desarrollo guiado por specs (SDD) | `specs/` antes del código |
| 14 | n8n | M7: flujo de alerta de stock bajo |
| 16 | Multiagentes, PR y CI | Forma de trabajo de todo el proyecto |
| 4, 6, 15 | Web Builder, RAG, Jev | No están en el alcance aprobado. RAG sería el primer extra si sobra tiempo. |

## 9. Forma de trabajo

### Equipo de agentes

César es el director del proyecto: define prioridades, revisa y aprueba. Claude Code (modelo Claude Opus 5.5) orquesta y reparte el trabajo.
Los agentes que implementan y el advisor son subagentes Sonnet 5.5, igual que en el Proyecto 2.

| Agente | Responsabilidad |
|---|---|
| Orquestador | Divide el trabajo, asigna issues, integra resultados e informa a César |
| Analista | Specs, reglas de negocio y criterios de aceptación |
| Backend | Modelos, migraciones, servicios y API |
| Frontend | Interfaz en React, usabilidad y accesibilidad |
| IA e integraciones | Servidor MCP, agente con Ollama y flujo de n8n |
| QA | Pruebas unitarias, de integración y de aceptación |
| Advisor | Revisa en solo lectura el trabajo de otro agente antes de subirlo. Nunca revisa código propio |

### Ciclo de cada issue

Nada se sube a GitHub sin pasar por los pasos 1 a 6.

1. **Issue:** leer objetivo, alcance, criterios de aceptación y dependencias.
2. **Rama y worktree:** crear desde `main` la rama `feature/<n>-descripcion`, `fix/<n>-descripcion` o
   `docs/<n>-descripcion`, en su propio `git worktree`.
3. **Implementar:** el agente actualiza la spec si cambia el comportamiento, programa, escribe las pruebas y
   registra el trabajo en `docs/ai-log.md`. Todo queda local.
4. **Probar:** el orquestador corre él mismo la suite completa y el análisis de código.
5. **Advisor:** otro agente revisa el cambio contra el issue y las specs, y clasifica sus hallazgos:
   - **MUST-FIX:** error o criterio incumplido. Bloquea la subida.
   - **SHOULD-FIX:** se corrige, o se documenta por qué no.
   - **NICE-TO-HAVE:** opcional.
6. **Corregir y volver a probar:** si hubo MUST-FIX, el advisor revisa de nuevo.
7. **Subir:** se hacen el commit, el push y el PR, con `Closes #<n>`, el resultado real
   de las pruebas y el resumen del advisor.
8. **Probar antes del merge:** la CI debe pasar, la rama debe estar al día con `main` y el cambio se prueba en la
   aplicación funcionando.
9. **Merge:** César delegó el merge en el orquestador (13/12/2026), solo si los pasos 1 a 8 están completos. César
   recibe un resumen de cada PR y puede pedir cambios. Después se vuelven a correr las pruebas en `main`.

Los issues sin dependencias entre sí se trabajan en paralelo. Cada PR va directo a `main`, no a la rama de otro issue.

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
| 11 | Alertas de stock bajo con n8n | M7 | IA e integraciones | 5, 7 |
| 12 | Servidor MCP de consultas | M8 | IA e integraciones | 7, 9 |
| 13 | Agente de consultas y defensas contra prompt injection | M8 | IA e integraciones | 12 |
| 14 | Interfaz: sesión, catálogo e inventario | M1, M2, M3, M6 | Frontend | 4, 5, 6 |
| 15 | Interfaz: ventas, devoluciones y promociones | M4, M5 | Frontend | 7, 8, 9, 14 |
| 16 | Interfaz: reportes, alertas y consultas con IA | M7, M8 | Frontend | 10, 11, 13, 14 |
| 17 | Datos de demostración y validación completa | Todos | QA | 15, 16 |
| 18 | README, historial de cambios y presentación | - | Analista | 17 |

## 11. Calendario

| Día | Camino crítico, en orden | En paralelo |
|---|---|---|
| Domingo 13 | Plan, repositorio e issues | Specs (2) |
| Lunes 14 | 1 → 3 → 4 → 5 → 7 → 9 | 6 y 8. La interfaz 14 empieza después del 3 con datos simulados según `specs/api.md`; su merge espera a 4, 5 y 6 |
| Martes 15 | 12 → 13 → 16 → 17 | 10, 11, 14 y 15. **Sin funcionalidades nuevas después de esta noche** |
| Miércoles 16 | 18 → ensayo → **entrega en Teams antes de las 3:00 PM** | Correcciones de la demo |

El calendario es ajustado: un problema en el camino crítico atrasa todo lo que sigue.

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
├── scripts/                # Datos de demostración
├── mcp_server/             # Servidor MCP de solo lectura y sus pruebas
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
├── .env.example            # Variables necesarias, sin secretos
├── AGENTS.md
├── CHANGELOG.md
├── PROYECTO.md
└── README.md
```

## 13. Cuándo está terminado un issue

- [ ] Cumple sus criterios de aceptación.
- [ ] Tiene pruebas, y la suite completa y Ruff pasan.
- [ ] Las specs y el registro de IA están actualizados.
- [ ] El advisor no dejó ningún MUST-FIX abierto.
- [ ] La CI pasa y el cambio se probó en la aplicación antes del merge.
- [ ] César recibió un resumen del cambio y puede explicarlo.

## 14. Decisiones

| Tema | Estado |
|---|---|
| Arquitectura y stack | Definidos por el diagrama original |
| Repositorio | `inventarioVentas`, público |
| Canal del aviso de n8n | Correo (decisión de César; el diagrama permite Telegram o correo) |
| Instalación de PostgreSQL | Versión 17 instalada y en ejecución en el puerto 5432 |
| Nombre de la tienda | Percha |
| n8n | Disponible en el equipo; falta crear el flujo |
| Cuenta de correo para n8n | Pendiente: César configura la credencial directamente en n8n; nunca va al repositorio |
| Ollama con `qwen3:4b` | Instalado |
| Demo en el salón | **[Propuesta]** Todo corre en la laptop de César, con un video de respaldo. El correo necesita internet |
| Entrega en Teams | Confirmar en la asignación si se sube el enlace del repositorio, un archivo o ambos |
