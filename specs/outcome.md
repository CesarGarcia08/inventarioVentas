# Sistema de Inventario y Ventas para una tienda de ropa pequeña

## Problema
La tienda controla sus productos, tallas, colores y ventas a mano (cuaderno u hojas de Excel). Por eso:

- No sabe con certeza cuántas unidades quedan de cada talla y color.
- Vende prendas que ya no tiene, o pierde ventas porque no repuso a tiempo.
- Comete errores al calcular descuentos e ITBMS, y algunas promociones dejan el precio por debajo del costo.
- No queda registro de quién vendió, devolvió o ajustó el inventario, ni por qué.
- Saber qué se vende más o cuánto vale el inventario toma horas de revisar registros.

## Usuarios
- **Administrador (dueño):** gestiona productos, proveedores, compras, promociones y reportes.
- **Vendedor:** registra ventas y devoluciones.

## Outcome (resultado que queremos para el usuario)
**Que la tienda controle en un solo lugar su inventario exacto por talla y color, y pueda vender, reponer y decidir con datos al día, sin hacer cálculos a mano.**

Con el sistema, el usuario podrá:

- Ver el stock real de cada variante, que se actualiza solo con cada venta, compra, devolución o ajuste.
- Registrar una venta con subtotal, descuento, ITBMS y total calculados automáticamente, sin poder vender una variante sin stock.
- Recibir un aviso automático (n8n) cuando una variante llegue a su stock mínimo.
- Aplicar promociones sin riesgo de vender por debajo del costo.
- Saber quién hizo cada movimiento de inventario y el motivo.
- Consultar reportes y hacerle preguntas en lenguaje natural a un agente de IA (vía MCP), por ejemplo: *"¿Qué tallas de jeans se vendieron más este mes?"*

## ¿Cómo sabremos que se logró?
- Ninguna venta de variantes sin stock.
- El stock del sistema coincide con el conteo físico.
- La alerta de stock bajo llega en el momento en que ocurre.
- Los reportes se obtienen en segundos, no en horas.
- El 100 % de los movimientos queda registrado con usuario y motivo.
