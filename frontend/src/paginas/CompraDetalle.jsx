import { Link, useLocation, useParams } from 'react-router-dom'
import { compras } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { dinero, fechaHora } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'

export default function CompraDetalle() {
  const { id } = useParams()
  useTitulo(`Compra #${id}`)
  const ubicacion = useLocation()
  const compra = useCargar(() => compras.obtener(id), id)

  if (compra.cargando) return <Cargando texto="Cargando la compra…" filas={4} />
  if (compra.error) return <ErrorCarga error={compra.error} alReintentar={compra.recargar} />
  const c = compra.datos

  return (
    <section className="pantalla" aria-labelledby="t-cd">
      <Encabezado id="t-cd" titulo={<>Compra #{c.id}</>} migas={<><Link to="/compras">Compras</Link> / Compra #{c.id}</>} />
      {ubicacion.state?.guardada && (
        <Aviso tipo="ok" titulo="Compra guardada">
          El stock ya aumentó con esta compra. Este es el total que calculó el sistema.
        </Aviso>
      )}
      <div className="tarjeta">
        <dl className="lista-datos">
          <dt>Proveedor</dt>
          <dd>{c.proveedor.nombre}</dd>
          <dt>Documento</dt>
          <dd>{c.numero_documento ?? '—'}</dd>
          <dt>Fecha</dt>
          <dd>{fechaHora(c.fecha)}</dd>
          <dt>Registrada por</dt>
          <dd>{c.usuario.nombre}</dd>
          <dt>Notas</dt>
          <dd style={{ fontWeight: 400 }}>{c.notas ?? '—'}</dd>
          <dt>Total</dt>
          <dd className="precio" style={{ fontSize: '1.125rem' }}>{dinero(c.total)}</dd>
        </dl>
      </div>
      <Tabla etiqueta={`Artículos de la compra #${c.id}`}>
          <caption>Artículos</caption>
          <thead>
            <tr>
              <th scope="col">SKU</th>
              <th scope="col" className="num">Cantidad</th>
              <th scope="col" className="num">Costo unitario</th>
            </tr>
          </thead>
          <tbody>
            {c.articulos.map((a) => (
              <tr key={a.variante_id}>
                <th scope="row" className="sku">{a.sku}</th>
                <td className="num">{a.cantidad}</td>
                <td className="num">{dinero(a.costo_unitario)}</td>
              </tr>
            ))}
          </tbody>
        </Tabla>
      <div className="botones">
        <Link className="btn" to="/compras/nueva">
          Registrar otra compra
        </Link>
        <Link className="btn btn-sec" to="/compras">
          Volver a compras
        </Link>
      </div>
    </section>
  )
}
