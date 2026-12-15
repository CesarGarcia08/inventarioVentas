import { useRef } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { productos } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Prenda from '../componentes/Prenda.jsx'
import Tabla, { useRolesDeTabla } from '../componentes/Tabla.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { dinero, mayuscula, situacionStock } from '../utilidades/formato.js'
import { useCargar, useEnvio, useTitulo } from '../utilidades/hooks.js'
import { colorDe, compararTallas } from '../utilidades/prendas.js'

const UNIDADES = (n) => `${n} ${n === 1 ? 'unidad' : 'unidades'}`

// Compara textos sin distinguir mayúsculas ni espacios de más ("M" y "m " son la misma talla).
const clave = (texto) => String(texto).trim().replace(/\s+/g, ' ').toLowerCase()

// Colores y tallas que existen en las variantes (sin repetir, con la primera grafía y en el orden habitual de las tallas).
function ordenarMatriz(variantes) {
  const colores = new Map()
  const tallas = new Map()
  for (const v of variantes) {
    if (!colores.has(clave(v.color))) colores.set(clave(v.color), v.color.trim())
    if (!tallas.has(clave(v.talla))) tallas.set(clave(v.talla), v.talla.trim())
  }
  return { colores: [...colores], tallas: [...tallas].sort((a, b) => compararTallas(a[1], b[1])) }
}

// Matriz talla x color con el stock de cada variante. El administrador ajusta el stock desde la casilla.
// Con muchas tallas la tarjeta se desplaza horizontalmente: la página nunca se ensancha.
function MatrizStock({ producto, esAdministrador }) {
  const tabla = useRef(null)
  useRolesDeTabla(tabla, { etiquetas: false })
  const { colores, tallas } = ordenarMatriz(producto.variantes)
  return (
    <div className="matriz" tabIndex={0} role="region" aria-label={`Matriz de stock de ${producto.nombre}`}>
      <table ref={tabla} style={{ '--n': tallas.length }}>
        <caption className="solo-lector">Stock por color y talla de {producto.nombre}</caption>
        <thead>
          <tr>
            <th scope="col">Color</th>
            {tallas.map(([k, t]) => (
              <th scope="col" key={k}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {colores.map(([kc, color]) => (
            <tr key={kc}>
              <th scope="row">
                <i className="muestra" style={{ background: colorDe(color).hex }} aria-hidden="true" />
                {mayuscula(color)}
              </th>
              {tallas.map(([kt, talla]) => {
                const coinciden = producto.variantes.filter((x) => clave(x.talla) === kt && clave(x.color) === kc)
                if (coinciden.length === 0) {
                  return (
                    <td key={kt}>
                      {esAdministrador ? (
                        <Link className="casilla no" to={`/productos/${producto.id}/variantes/nueva`} aria-label={`Agregar la talla ${talla} en ${color}`}>
                          <span className="talla">Talla {talla}</span>
                          <span>Agregar</span>
                        </Link>
                      ) : (
                        <div className="casilla no">
                          <span className="talla">Talla {talla}</span>
                          <span>No hay</span>
                        </div>
                      )}
                    </td>
                  )
                }
                return (
                  <td key={kt}>
                    {coinciden.map((v) => {
                      const situacion = situacionStock(v)
                      const clase = `casilla ${situacion.clase === 'ok' ? '' : situacion.clase}`.trim()
                      const contenido = (
                        <>
                          <span className="talla">Talla {v.talla}</span>
                          <b>{v.stock}</b>
                          <small>{situacion.clase === 'ok' ? 'Suficiente' : situacion.texto}</small>
                        </>
                      )
                      return esAdministrador ? (
                        <Link key={v.id} className={clase} to={`/inventario/ajustes?variante=${v.id}`} aria-label={`Ajustar el stock, talla ${v.talla}, ${v.color}: ${UNIDADES(v.stock)}, ${situacion.texto.toLowerCase()}`}>
                          {contenido}
                        </Link>
                      ) : (
                        <div key={v.id} className={clase}>
                          {contenido}
                        </div>
                      )
                    })}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function ProductoDetalle() {
  const { id } = useParams()
  const { esAdministrador } = useSesion()
  const ubicacion = useLocation()
  const producto = useCargar(() => productos.obtener(id), id)
  useTitulo(producto.datos?.nombre ?? 'Producto')
  const { enviando, error, enviar } = useEnvio()

  if (producto.cargando) return <Cargando texto="Cargando el producto…" filas={4} />
  if (producto.error) return <ErrorCarga error={producto.error} alReintentar={producto.recargar} />
  const p = producto.datos
  const verCosto = 'precio_costo' in p

  async function cambiarEstado() {
    const respuesta = await enviar(() => productos.cambiar(p.id, { activo: !p.activo }))
    if (respuesta) producto.recargar()
  }

  const enTienda = p.variantes.reduce((suma, v) => suma + v.stock, 0)
  const colorPrincipal = p.variantes[0]?.color

  return (
    <section className="pantalla" aria-labelledby="t-producto">
      <p className="migas">
        <Link to="/productos">Productos</Link> / {p.nombre}
      </p>
      {ubicacion.state?.aviso && <Aviso tipo="ok" titulo={ubicacion.state.aviso} />}
      <AvisoError error={error} titulo="No se pudo cambiar el estado" />
      <div className="hero">
        <div className="cuelga">
          <Prenda categoria={p.categoria.nombre} color={colorPrincipal} colgada />
        </div>
        <div className="info">
          <div>
            <h1 id="t-producto">
              {p.nombre}{' '}
              {esAdministrador && <span className="etiqueta-estado estado">{p.activo ? 'Activo' : 'Inactivo'}</span>}
            </h1>
            <p style={{ marginTop: '0.6rem' }}>
              {p.categoria.nombre}
              {p.descripcion ? `. ${p.descripcion}` : ''}
            </p>
          </div>
          <dl className="datos">
            <div>
              <dt>Precio de venta</dt>
              <dd>{dinero(p.precio_venta)}</dd>
            </div>
            {verCosto && (
              <div>
                <dt>Costo de compra</dt>
                <dd>{dinero(p.precio_costo)}</dd>
              </div>
            )}
            <div>
              <dt>En tienda</dt>
              <dd>{UNIDADES(enTienda)}</dd>
            </div>
          </dl>
          {esAdministrador && (
            <div className="acciones">
              <Link className="btn" to={`/productos/${p.id}/editar`}>
                Editar producto
              </Link>
              <button className={`btn ${p.activo ? 'btn-sec' : ''}`} type="button" onClick={cambiarEstado} disabled={enviando}>
                {p.activo ? 'Desactivar producto' : 'Activar producto'}
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="seccion">
        <div>
          <h2>Tallas y colores</h2>
          <p>{esAdministrador ? 'Toca una casilla para ajustar el stock.' : 'Unidades que hay en tienda de cada talla y color.'}</p>
        </div>
        {esAdministrador && (
          <Link className="btn btn-sec" to={`/productos/${p.id}/variantes/nueva`}>
            Agregar variante
          </Link>
        )}
      </div>
      {p.variantes.length === 0 ? (
        <p className="ayuda">Este producto todavía no tiene variantes.</p>
      ) : (
        <>
          <MatrizStock producto={p} esAdministrador={esAdministrador} />
          <div className="seccion">
            <h2>Variantes</h2>
          </div>
          <Tabla etiqueta={`Variantes de ${p.nombre}`}>
            <caption className="solo-lector">Variantes de {p.nombre} con su stock</caption>
            <thead>
              <tr>
                <th scope="col">Talla</th>
                <th scope="col">Color</th>
                <th scope="col">SKU</th>
                <th scope="col" className="num">Stock</th>
                <th scope="col" className="num">Stock mínimo</th>
                <th scope="col">Situación</th>
                {esAdministrador && <th scope="col">Acciones</th>}
              </tr>
            </thead>
            <tbody>
              {p.variantes.map((v) => {
                const situacion = situacionStock(v)
                return (
                  <tr key={v.id}>
                    <th scope="row">{v.talla}</th>
                    <td>{v.color}</td>
                    <td className="sku">{v.sku}</td>
                    <td className="num">{v.stock}</td>
                    <td className="num">{v.stock_minimo}</td>
                    <td>
                      <span className={`etiqueta-estado ${situacion.clase}`}>{situacion.texto}</span>
                    </td>
                    {esAdministrador && (
                      <td className="acciones">
                        <Link to={`/variantes/${v.id}/editar`} aria-label={`Editar la variante ${v.sku}`}>Editar</Link>
                        <Link to={`/inventario/ajustes?variante=${v.id}`} aria-label={`Ajustar el stock de ${v.sku}`}>Ajustar stock</Link>
                        <Link to={`/inventario/movimientos?variante_id=${v.id}`} aria-label={`Ver los movimientos de ${v.sku}`}>Ver movimientos</Link>
                      </td>
                    )}
                  </tr>
                )
              })}
            </tbody>
          </Tabla>
        </>
      )}
      <p className="leyenda">
        <strong>Stock bajo</strong>: quedan tantas unidades como el stock mínimo, o menos.{' '}
        {esAdministrador && 'El stock no se escribe a mano: cambia con compras, ventas, devoluciones y ajustes.'}
      </p>
    </section>
  )
}
