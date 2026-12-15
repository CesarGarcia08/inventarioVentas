import { Link, useLocation, useParams } from 'react-router-dom'
import { devoluciones, ventas } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import TotalesVenta from '../componentes/TotalesVenta.jsx'
import { descuentoTexto, dinero, fechaHora } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'

function Devoluciones({ ventaId }) {
  const lista = useCargar(() => devoluciones.listar({ venta_id: ventaId, tamano: 100 }), ventaId)
  if (lista.cargando) return <Cargando texto="Cargando las devoluciones de esta venta…" filas={2} columnas={4} />
  if (lista.error) return <ErrorCarga error={lista.error} alReintentar={lista.recargar} />
  if (lista.datos.items.length === 0) return <p className="ayuda">Esta venta no tiene devoluciones.</p>
  return (
    <Tabla etiqueta={`Devoluciones de la venta #${ventaId}`}>
      <caption>Devoluciones de esta venta</caption>
      <thead>
        <tr>
          <th scope="col">N.º</th>
          <th scope="col">Fecha</th>
          <th scope="col">Motivo</th>
          <th scope="col" className="num">Reembolso</th>
        </tr>
      </thead>
      <tbody>
        {lista.datos.items.map((d) => (
          <tr key={d.id}>
            <th scope="row">
              <Link to={`/devoluciones/${d.id}`}>#{d.id}</Link>
            </th>
            <td>{fechaHora(d.fecha)}</td>
            <td className="libre">{d.motivo}</td>
            <td className="num">{dinero(d.monto_reembolso)}</td>
          </tr>
        ))}
      </tbody>
    </Tabla>
  )
}

export default function VentaDetalle() {
  const { id } = useParams()
  useTitulo(`Venta #${id}`)
  const ubicacion = useLocation()
  const venta = useCargar(() => ventas.obtener(id), id)

  if (venta.cargando) return <Cargando texto="Cargando la venta…" filas={4} />
  if (venta.error) return <ErrorCarga error={venta.error} alReintentar={venta.recargar} />
  const v = venta.datos
  // Unidades (enteros) que quedan por devolver en cada línea.
  const pendientes = v.articulos.map((a) => a.cantidad - a.cantidad_devuelta)
  const hayPendientes = pendientes.some((n) => n > 0)

  return (
    <section className="pantalla" aria-labelledby="t-vd">
      <p className="migas">
        <Link to="/ventas">Ventas</Link> / Venta #{v.id}
      </p>
      {ubicacion.state?.registrada && (
        <Aviso tipo="ok" titulo="Venta registrada" enfocar>
          El stock ya se descontó. Estos son los totales que calculó el sistema.
        </Aviso>
      )}
      <div className="cabecera">
        <h1 id="t-vd">Venta #{v.id}</h1>
        <div className="acciones">
          <Link className="btn" to="/ventas/nueva">
            Nueva venta
          </Link>
          {hayPendientes ? (
            <Link className="btn btn-sec" to={`/ventas/${v.id}/devolver`}>
              Registrar devolución
            </Link>
          ) : (
            <span className="ayuda">Todo lo vendido ya se devolvió.</span>
          )}
        </div>
      </div>
      <div className="tarjeta">
        <dl className="lista-datos">
          <dt>Fecha</dt>
          <dd>{fechaHora(v.fecha)}</dd>
          <dt>Vendedor</dt>
          <dd>{v.usuario.nombre}</dd>
          <dt>Nota</dt>
          <dd style={{ fontWeight: 400 }}>{v.notas ?? '—'}</dd>
        </dl>
      </div>
      <Tabla etiqueta={`Artículos de la venta #${v.id}`}>
        <caption>Artículos</caption>
        <thead>
          <tr>
            <th scope="col">Prenda</th>
            <th scope="col" className="num">Cantidad</th>
            <th scope="col" className="num">Precio</th>
            <th scope="col">Promoción</th>
            <th scope="col" className="num">Descuento</th>
            <th scope="col" className="num">Importe</th>
            <th scope="col" className="num">Devueltas</th>
          </tr>
        </thead>
        <tbody>
          {v.articulos.map((a) => (
            <tr key={a.id}>
              <th scope="row" className="libre">
                {a.producto}
                <small className="ayuda" style={{ display: 'block', fontWeight: 400 }}>
                  Talla {a.talla} · {a.color} · <span className="sku">{a.sku}</span>
                </small>
              </th>
              <td className="num">{a.cantidad}</td>
              <td className="num">{dinero(a.precio_unitario)}</td>
              <td className="libre">
                {a.promocion ? `${a.promocion.nombre} (${a.promocion.descuento_pct} %)` : '—'}
                {a.descuento_limitado && <span className="etiqueta-estado bajo">Limitado al costo</span>}
              </td>
              <td className="num">{descuentoTexto(a.descuento_monto)}</td>
              <td className="num">{dinero(a.importe_neto)}</td>
              <td className="num">{a.cantidad_devuelta}</td>
            </tr>
          ))}
        </tbody>
      </Tabla>
      <div className="tarjeta tarjeta-totales">
        <TotalesVenta venta={v} />
      </div>
      <h2>Devoluciones</h2>
      <Devoluciones ventaId={v.id} />
      <div className="botones">
        <Link className="btn btn-sec" to="/ventas">
          Volver a ventas
        </Link>
      </div>
    </section>
  )
}
