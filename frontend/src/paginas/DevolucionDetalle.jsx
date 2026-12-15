import { Link, useLocation, useParams } from 'react-router-dom'
import { devoluciones } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { dinero, fechaHora } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'

export default function DevolucionDetalle() {
  const { id } = useParams()
  useTitulo(`Devolución #${id}`)
  const ubicacion = useLocation()
  const devolucion = useCargar(() => devoluciones.obtener(id), id)

  if (devolucion.cargando) return <Cargando texto="Cargando la devolución…" filas={4} />
  if (devolucion.error) return <ErrorCarga error={devolucion.error} alReintentar={devolucion.recargar} />
  const d = devolucion.datos

  return (
    <section className="pantalla" aria-labelledby="t-dd">
      <Encabezado id="t-dd" titulo={<>Devolución #{d.id}</>} migas={<><Link to="/devoluciones">Devoluciones</Link> / Devolución #{d.id}</>} />
      {ubicacion.state?.registrada && (
        <Aviso tipo="ok" titulo="Devolución registrada" enfocar>
          Las prendas volvieron al stock. Este es el reembolso que calculó el sistema.
        </Aviso>
      )}
      <div className="tarjeta">
        <dl className="lista-datos">
          <dt>Venta</dt>
          <dd>
            <Link to={`/ventas/${d.venta_id}`}>Venta #{d.venta_id}</Link>
          </dd>
          <dt>Fecha</dt>
          <dd>{fechaHora(d.fecha)}</dd>
          <dt>Registrada por</dt>
          <dd>{d.usuario.nombre}</dd>
          <dt>Motivo</dt>
          <dd style={{ fontWeight: 400 }}>{d.motivo}</dd>
        </dl>
      </div>
      <Tabla etiqueta={`Artículos de la devolución #${d.id}`}>
        <caption>Artículos devueltos</caption>
        <thead>
          <tr>
            <th scope="col">SKU</th>
            <th scope="col" className="num">Cantidad</th>
            <th scope="col" className="num">Reembolso sin ITBMS</th>
          </tr>
        </thead>
        <tbody>
          {d.articulos.map((a) => (
            <tr key={a.detalle_venta_id}>
              <th scope="row" className="sku">{a.sku}</th>
              <td className="num">{a.cantidad}</td>
              <td className="num">{dinero(a.monto_base)}</td>
            </tr>
          ))}
        </tbody>
      </Tabla>
      <div className="tarjeta tarjeta-totales">
        <dl className="totales" aria-label="Reembolso">
          <div>
            <dt>Base</dt>
            <dd>{dinero(d.monto_base)}</dd>
          </div>
          <div>
            <dt>ITBMS</dt>
            <dd>{dinero(d.monto_itbms)}</dd>
          </div>
          <div className="total-final">
            <dt>Reembolso</dt>
            <dd>{dinero(d.monto_reembolso)}</dd>
          </div>
        </dl>
        <p className="ayuda">No hay pagos reales: el reembolso es un monto registrado.</p>
      </div>
      <div className="botones">
        <Link className="btn" to={`/ventas/${d.venta_id}`}>
          Ver la venta
        </Link>
        <Link className="btn btn-sec" to="/devoluciones">
          Volver a devoluciones
        </Link>
      </div>
    </section>
  )
}
