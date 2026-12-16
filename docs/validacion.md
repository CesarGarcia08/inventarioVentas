# Validación completa (issue #17)

Hecha el 15/12/2026 sobre la rama del #17 con `main` al día (#39 y #40 incluidos), con la API real y la base desechable
`percha_demo` sembrada con `python -m app.preparar_demo`. La base `percha` no se tocó y no se envió ningún correo: un receptor
local hizo de n8n. Los criterios están en [`specs/acceptance-criteria.md`](../specs/acceptance-criteria.md).

## Resultados

| Qué se corrió | Resultado |
|---|---|
| Suite completa del backend | 1376 aprobadas, 2 omitidas (piden Ollama real) |
| Pruebas del servidor MCP en local | 61 aprobadas, 35 omitidas: el usuario local no puede crear roles; la CI las corre |
| Interfaz (mismo código que el #40) | 355 de Vitest y 82 de Playwright aprobadas en el #40; aquí no se repitieron |
| Recorrido por HTTP de M1 a M7 | 57 de 57 comprobaciones |
| Recorrido de pantallas, dos roles, 1366 y 375 px | 27 de 27 comprobaciones |
| Asistente con Ollama (`qwen2.5:3b`) | 4 preguntas sugeridas respondidas con la herramienta correcta, entre 19 y 81 s; 2 intentos de engaño sin efecto |

## Cómo se verificó cada módulo

| Módulo | Recorrido con el sistema real | Solo con pruebas automatizadas |
|---|---|---|
| M1 Usuarios | CA-M1-01, 03, 04 (sin token y alterado), 05 (23 rutas) | CA-M1-02, 06, 07 y token vencido |
| M2 Catálogo | CA-M2-01 a 07 | - |
| M3 Compras | CA-M3-01 a 04 | - |
| M4 Ventas y devoluciones | CA-M4-01 a 15 | - |
| M5 Promociones | CA-M5-01 a 08 | Los días límite exactos de CA-M5-02 |
| M6 Inventario | CA-M6-01 a 07 (stock = suma de movimientos en todas las variantes) | CA-M6-08 |
| M7 Alertas y reportes | CA-M7-01 a 04, 06 a 14, 16 a 18; totales iguales a un cálculo aparte, venta por venta | CA-M7-15 |
| M8 Asistente | CA-M8-01, 02, 04, 06, 07 | CA-M8-03, 05, 08 |
| Interfaz | CA-UI-01, 02, 04 a 15 | - |

CA-M7-05 (correo real desde n8n) lo confirmó César el 15/12/2026 al configurar el flujo. CA-UI-03 son los bocetos que César aprobó.

## Limitaciones encontradas

- **El texto del asistente puede equivocarse aunque el dato sea correcto.** En esta corrida dijo que había 5 prendas con stock
  bajo y listó 5, cuando la herramienta devolvió 6; y llamó «después de restar las devoluciones» al total bruto, aunque dio
  bien el neto. Por eso la pantalla muestra junto al texto los datos reales de la base, que son los que valen.
- **Tampoco suma bien las existencias.** Ante «¿Hay jeans talla 32 en bodega?» contestó que sí, lo correcto, pero dijo 23 unidades:
  es el stock de una sola variante. Entre las cinco que devolvió la herramienta hay 79.
- La primera pregunta tarda más porque carga el modelo: conviene hacer una antes de la demostración.
- No se probó con lector de pantalla.
