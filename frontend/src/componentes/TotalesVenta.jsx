import { descuentoTexto, dinero } from '../utilidades/formato.js'

// Totales tal como los calculó el backend (RN-12). Aquí no se suma ni se multiplica nada: solo se muestran.
export default function TotalesVenta({ venta, etiqueta = 'Totales de la venta' }) {
  return (
    <dl className="totales" aria-label={etiqueta}>
      <div>
        <dt>Subtotal</dt>
        <dd>{dinero(venta.subtotal)}</dd>
      </div>
      <div>
        <dt>Descuento</dt>
        <dd>{descuentoTexto(venta.descuento_total)}</dd>
      </div>
      <div>
        <dt>Base imponible</dt>
        <dd>{dinero(venta.base_imponible)}</dd>
      </div>
      <div>
        <dt>ITBMS ({venta.itbms_pct} %)</dt>
        <dd>{dinero(venta.itbms)}</dd>
      </div>
      <div className="total-final">
        <dt>Total</dt>
        <dd>{dinero(venta.total)}</dd>
      </div>
    </dl>
  )
}
