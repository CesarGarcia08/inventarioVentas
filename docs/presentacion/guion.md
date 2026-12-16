# Guion de la presentación (4 minutos)

Los tiempos son una estimación: hay que ensayarlo con cronómetro.

Láminas: [`Percha_presentacion.pptx`](Percha_presentacion.pptx). Cada lámina trae su resumen en las notas del orador.

## Antes de entrar al salón

1. Conecta el cargador y ten internet: n8n lo necesita para mandar el correo.
2. Corre el comando de la demostración **ese mismo día** (README, «Preparar la demostración») y apunta `DATABASE_URL` y `MCP_DATABASE_URL` a `percha_demo`.
3. Enciende n8n (`npx n8n`), Ollama, el backend y el frontend. Cierra lo demás: la laptop tiene poca memoria.
4. Abre dos pestañas en <http://localhost:5173>. Pestaña A: administrador, en «Asistente de IA». Pestaña B: vendedor, en «Nueva venta». Cada pestaña guarda su propia sesión.
5. **Justo antes de tu turno**, haz una pregunta de calentamiento al asistente: la primera carga el modelo y puede tardar más de un minuto. Si pasa un rato sin uso, Ollama lo descarga y hay que repetirla.
6. La sesión vence a los 60 minutos. Si vas a esperar más, pon `JWT_EXPIRA_MINUTOS=240` en el `.env` antes de encender el backend.
7. No vendas `JEAN-32` al ensayar: queda a una unidad de su mínimo y la alerta solo sale una vez. Si ya lo vendiste, apaga el backend y corre otra vez el comando.

## Láminas (2 minutos)

| Tiempo | Lámina | Qué decir |
|---|---|---|
| 0:00 a 0:25 | 1. Percha | «Una tienda de ropa lleva sus tallas, colores y ventas a mano. Por eso vende prendas que ya no tiene y se equivoca con los descuentos y el ITBMS. Percha lleva el inventario exacto por talla y color en un solo lugar.» |
| 0:25 a 0:55 | 2. Arquitectura | «Construí la arquitectura que envié: los componentes son los mismos. Cambió el modelo de IA, porque con el original 3 de 4 preguntas no terminaban en cinco minutos en mi laptop. El servidor MCP solo puede leer, y eso lo impone la base de datos, no el código.» |
| 0:55 a 1:25 | 3. Entregables | «De la lista de entregables elegí cuatro: specs, issues con sus PRs, pruebas y modelo de datos. Primero escribí las specs: 26 reglas y 100 criterios de aceptación. Cada issue tuvo su rama y su pull request. Hay 1376 pruebas del backend con PostgreSQL real. El modelo tiene 14 tablas, y el stock siempre es la suma de sus movimientos.» |
| 1:25 a 2:00 | 4. AI Development Log | «Yo dirigí: aprobé cada issue y los diseños. Un agente programa y otro revisa sin poder editar. El registro también guarda los errores. Por ejemplo, el asistente dijo que había 23 jeans talla 32 y eran 79. Por eso la pantalla siempre muestra los datos reales junto al texto.» |

En la lámina 3, cada tarjeta tiene un enlace al repositorio. Úsalos para responder preguntas, no durante los 4 minutos.

## Demo (2 minutos)

| Tiempo | Pestaña | Qué hacer | Qué decir |
|---|---|---|---|
| 2:00 | Lámina 5 | Mostrarla unos segundos | «Voy a seguir una venta por todo el sistema.» |
| 2:10 | A, administrador | Enviar «¿Qué tallas de jeans se vendieron más este mes?» y pasar a la otra pestaña **sin cambiar de pantalla en esta** | «Le pregunto a la IA local y la dejo trabajando.» |
| 2:20 | B, vendedor | Escribir `JEAN-32`, Enter y «Confirmar venta» | «El descuento y el ITBMS los calcula el sistema; el vendedor no puede cambiarlos.» |
| 2:50 | Correo | Mostrar el aviso de stock bajo | «La prenda llegó a su mínimo y n8n avisó por correo.» |
| 3:10 | A, administrador | Leer la respuesta y señalar la tabla. Si aún no termina, pasar a «Ventas» en la pestaña B y volver: salir de esta pantalla cancela la pregunta | «La IA consultó la base por MCP, solo en lectura. Lo que vale es esta tabla.» |
| 3:35 | A, administrador | Abrir «Reportes» | «Ventas, devoluciones y ganancia al día, con la venta que acabo de hacer.» |
| 3:55 | - | Cerrar | «Eso es Percha. Gracias.» |

## Si algo falla

- **No llega el correo:** abre «Alertas de stock». La alerta queda registrada aunque n8n esté apagado, y la venta no se pierde. Es una regla del sistema (RN-23).
- **La IA no termina:** sigue con los reportes y vuelve al final. Si Ollama está apagado, el resto del sistema funciona igual (RN-26).
- **No abre la aplicación:** cuenta el recorrido con las capturas de las láminas 1 y 5 como respaldo.
