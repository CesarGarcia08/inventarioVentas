import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { alertas, categorias, promociones, reportes, variantes, ventas } from '../api/servicios.js'
import Etiqueta from '../componentes/Etiqueta.jsx'
import PerchaVacia from '../componentes/PerchaVacia.jsx'
import Prenda from '../componentes/Prenda.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { useCatalogo } from '../utilidades/catalogo.js'
import { fechaLarga, hoyPanama, nombreDelMes, primerDiaDelMes } from '../utilidades/fechas.js'
import { dinero, fechaDia, fechaHora, porcentaje } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'
import { AZUL_MEZCLILLA } from '../utilidades/prendas.js'

const COLGADAS = 6 // alertas o promociones que caben en el riel
const RECIENTES = 4

const ICONOS = {
  venta: 'M4 5h2l2 10h9l2-7H7M10 19h.01M17 19h.01',
  compra: 'M5 8h14l-1 12H6ZM9 8a3 3 0 0 1 6 0',
  ajuste: 'M5 4v16M12 4v16M19 4v16M3 9h4M10 15h4M17 8h4',
  reporte: 'M5 20V10M12 20V4M19 20v-7M3 20h18',
  devolucion: 'M9 7 4 12l5 5M4 12h11a5 5 0 0 1 0 10h-3',
}

function Tarea({ a, icono, principal = false, grande = false, children }) {
  return (
    <Link className={`btn${principal ? '' : ' btn-sec'}${grande ? ' btn-grande' : ''}`} to={a}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d={ICONOS[icono]} />
      </svg>
      {children}
    </Link>
  )
}

// Cada bloque carga y falla por separado: un error en uno no tapa los demás.
function Bloque({ bloque, que, filas = 1, children }) {
  if (bloque.cargando) {
    return (
      <div aria-busy="true" className="cargando-bloque">
        <span className="solo-lector">Cargando {que}…</span>
        {Array.from({ length: filas }, (_, i) => (
          <span key={i} className="esqueleto" style={{ width: `${80 - ((i * 17) % 35)}%` }} />
        ))}
      </div>
    )
  }
  if (bloque.error) {
    return (
      <div role="alert" className="falla">
        <p>
          No se pudo cargar: {que}. {bloque.error.mensaje}
        </p>
        <button type="button" className="boton-enlace" onClick={bloque.recargar}>
          Reintentar<span className="solo-lector">: {que}</span>
        </button>
      </div>
    )
  }
  return children(bloque.datos)
}

// El dinero llega como texto y se muestra tal cual.
function Cifra({ monto }) {
  return (
    <p className={`cifra${monto.startsWith('-') ? ' negativa' : ''}${monto.length > 8 ? ' larga' : ''}`}>
      <small>B/.</small> {monto}
    </p>
  )
}

function VentasRecientes({ conDevolver = false, children }) {
  const bloque = useCargar(() => ventas.listar({ pagina: 1, tamano: RECIENTES }), 'recientes')
  return (
    <section className="bloque" aria-labelledby="t-recientes">
      <div className="panel-cab">
        <h2 id="t-recientes">Ventas recientes</h2>
        <Link to="/ventas">Ver ventas</Link>
      </div>
      <Bloque bloque={bloque} que="las ventas recientes" filas={4}>
        {({ items }) =>
          items.length === 0 ? (
            <p className="nada">Todavía no hay ventas. La primera aparecerá aquí.</p>
          ) : (
            <ul className={`recientes${conDevolver ? ' con-accion' : ''}`}>
              {items.map((v) => (
                <li key={v.id}>
                  <Link className="n" to={`/ventas/${v.id}`} aria-label={`Venta #${v.id}`}>
                    #{v.id}
                  </Link>
                  <span className="q">
                    {v.usuario.nombre}
                    <small>{fechaHora(v.fecha)}</small>
                  </span>
                  <b>{dinero(v.total)}</b>
                  {conDevolver && (
                    <Link className="btn btn-sec btn-chico" to={`/ventas/${v.id}/devolver`} aria-label={`Devolver de la venta #${v.id}`}>
                      Devolver
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          )
        }
      </Bloque>
      {children}
    </section>
  )
}

// ---- Administrador ----

function tituloAlertas({ datos, cargando }) {
  if (cargando || !datos) return 'Alertas de stock'
  if (datos.total === 0) return 'No hay alertas de stock abiertas'
  return datos.total === 1 ? '1 alerta de stock abierta' : `${datos.total} alertas de stock abiertas`
}

// El número es el stock de ahora, no el de cuando se emitió la alerta. Si no se pudo leer, no se inventa.
function quedan(variante) {
  if (!variante) return 'Stock bajo'
  if (variante.stock === 0) return 'Agotada'
  return variante.stock === 1 ? 'Queda 1' : `Quedan ${variante.stock}`
}

function PrendaConAlerta({ alerta, variante, cargando }) {
  const agotada = variante?.stock === 0
  return (
    <li>
      <Link className="colgada" to={variante ? `/productos/${variante.producto.id}` : '/alertas'}>
        <Prenda categoria={variante?.categoria.nombre} nombre={alerta.producto} color={alerta.color} colgada agotada={agotada} />
        <strong>{alerta.producto}</strong>{' '}
        <span className="variante">
          {alerta.talla}, {alerta.color}
        </span>{' '}
        <span className={`quedan${agotada ? ' agotada' : ''}`}>{cargando ? 'Consultando…' : quedan(variante)}</span>
      </Link>
    </li>
  )
}

function InicioAdministrador({ nombre }) {
  const hoy = useMemo(() => hoyPanama(), [])
  const mes = { desde: primerDiaDelMes(hoy), hasta: hoy }
  const nombreMes = nombreDelMes(hoy)
  const dia = Number(hoy.slice(8))
  const catalogo = useCatalogo()
  const ventasHoy = useCargar(() => reportes.ventasPorDia({ desde: hoy, hasta: hoy }), `hoy|${hoy}`)
  const ganancia = useCargar(() => reportes.ganancia({ ...mes, limite: 1 }), `ganancia|${hoy}`)
  const abiertas = useCargar(() => alertas.listar({ estado: 'abiertas', pagina: 1, tamano: COLGADAS }), 'alertas')
  const vendidos = useCargar(() => reportes.masVendidos({ ...mes, agrupar_por: 'producto', limite: 5 }), `vendidos|${hoy}`)
  const valor = useCargar(() => reportes.valorInventario(), 'valor')

  return (
    <section className="pantalla" aria-labelledby="t-inicio">
      <div className="escaparate">
        <div className="cabecera">
          <h1 id="t-inicio">Hola, {nombre}</h1>
          <nav className="acciones" aria-label="Tareas de hoy">
            <Tarea a="/ventas/nueva" icono="venta" principal>
              Nueva venta
            </Tarea>
            <Tarea a="/compras/nueva" icono="compra">
              Registrar compra
            </Tarea>
            <Tarea a="/inventario/ajustes" icono="ajuste">
              Ajustar inventario
            </Tarea>
            <Tarea a="/reportes" icono="reporte">
              Ver reportes
            </Tarea>
          </nav>
        </div>
        <div className="repisa">
          <p className="fecha-hoy">{fechaLarga(hoy)}</p>
          <div className="titulo-riel">
            <h2 id="t-alertas">
              {tituloAlertas(abiertas)}
              {abiertas.datos?.total > COLGADAS && <span className="nota"> Las {COLGADAS} más recientes</span>}
            </h2>
            <Link to="/alertas">Ver alertas</Link>
          </div>
          <div className="barra-riel" />
          <div className="etiquetas">
            <Etiqueta hilo>
              <h2>Ventas de hoy</h2>
              <Bloque bloque={ventasHoy} que="las ventas de hoy" filas={2}>
                {({ totales }) => (
                  <>
                    <Cifra monto={totales.ventas_total} />
                    <p>{totales.num_ventas === 1 ? '1 venta registrada' : `${totales.num_ventas} ventas registradas`}</p>
                    <p className="etq-pie">
                      Devuelto hoy: <span className="dinero">{dinero(totales.devoluciones_total)}</span>
                    </p>
                  </>
                )}
              </Bloque>
            </Etiqueta>
            <Etiqueta>
              <h2>Ganancia de {nombreMes}</h2>
              <Bloque bloque={ganancia} que="la ganancia del mes" filas={2}>
                {({ totales }) => (
                  <>
                    <Cifra monto={totales.ganancia} />
                    <p>{dia === 1 ? 'Del día 1' : `Del 1 al ${dia}`}, sin ITBMS</p>
                    <p className="etq-pie">{totales.ganancia.startsWith('-') ? 'Pérdida en lo que va del mes' : 'Devoluciones ya restadas'}</p>
                  </>
                )}
              </Bloque>
            </Etiqueta>
          </div>
          <div className="zona-alertas">
            <div className="barra-riel segunda" />
            <Bloque bloque={abiertas} que="las alertas" filas={3}>
              {({ items }) =>
                items.length === 0 ? (
                  <div className="sin-alertas">
                    <PerchaVacia />
                    <p>Cuando una variante llegue a su stock mínimo, aparecerá colgada aquí.</p>
                  </div>
                ) : (
                  <ul className="colgadas" aria-labelledby="t-alertas">
                    {items.map((a) => (
                      <PrendaConAlerta key={a.id} alerta={a} variante={catalogo.variantes.get(a.variante_id)} cargando={catalogo.cargando} />
                    ))}
                  </ul>
                )
              }
            </Bloque>
          </div>
        </div>
      </div>

      <div className="dos-paneles">
        <section className="bloque" aria-labelledby="t-vendidos">
          <div className="panel-cab">
            <h2 id="t-vendidos">Lo más vendido en {nombreMes}</h2>
            <Link to="/reportes">Ver todos</Link>
          </div>
          <Bloque bloque={vendidos} que="lo más vendido" filas={5}>
            {({ items }) =>
              items.length === 0 ? (
                <p className="nada">Todavía no hay ventas este mes.</p>
              ) : (
                <ol className="vendidos">
                  {items.map((p) => {
                    const datos = catalogo.productos.get(p.producto_id)
                    return (
                      <li key={p.producto_id}>
                        <span className="ficha">
                          <Prenda categoria={datos?.categoria} nombre={p.clave} color={datos?.colores[0]} tono={datos ? undefined : AZUL_MEZCLILLA} />
                        </span>
                        <Link to={`/productos/${p.producto_id}`}>{p.clave}</Link>
                        <span className="barras-h-pista" aria-hidden="true">
                          <span className="barras-h-barra" style={{ width: `${(p.unidades / items[0].unidades) * 100}%` }} />
                        </span>
                        <span className="u">
                          <strong>{p.unidades}</strong> {p.unidades === 1 ? 'unidad' : 'unidades'}
                        </span>
                      </li>
                    )
                  })}
                </ol>
              )
            }
          </Bloque>
        </section>
        <VentasRecientes>
          <div className="renglon-inventario">
            <Bloque bloque={valor} que="el valor del inventario">
              {(v) => (
                <p>
                  Inventario de hoy: <strong>{v.unidades} unidades</strong>, <strong className="dinero">{dinero(v.valor_venta)}</strong> a precio de venta.
                </p>
              )}
            </Bloque>
          </div>
        </VentasRecientes>
      </div>
    </section>
  )
}

// ---- Vendedor: nunca pide costos, ganancia, alertas ni reportes ----

function resumenBusqueda(mostradas, total) {
  if (total > mostradas) return `Se muestran ${mostradas} de ${total}. Escribe algo más para afinar la búsqueda.`
  return total === 1 ? '1 prenda encontrada.' : `${total} prendas encontradas.`
}

function disponibles(stock) {
  if (stock === 0) return 'Agotada'
  return stock === 1 ? '1 disponible' : `${stock} disponibles`
}

function Halladas({ q }) {
  const bloque = useCargar(() => variantes.listar({ q, pagina: 1, tamano: 4 }), `busca|${q}`)
  return (
    <Bloque bloque={bloque} que="la búsqueda" filas={4}>
      {({ items, total }) =>
        items.length === 0 ? (
          <p role="status">No hay prendas con «{q}». Revisa el SKU o prueba con otra palabra.</p>
        ) : (
          <>
            <ul className="halladas" aria-label="Prendas encontradas">
              {items.map((v) => (
                <li key={v.id}>
                  <span className="ficha">
                    <Prenda categoria={v.categoria.nombre} nombre={v.producto.nombre} color={v.color} />
                  </span>
                  <span>
                    <Link to={`/productos/${v.producto.id}`}>{v.producto.nombre}</Link>
                    <small>
                      Talla {v.talla}, {v.color}
                    </small>
                  </span>
                  <span className="der">
                    <b>{dinero(v.precio_venta)}</b>
                    <small>{disponibles(v.stock)}</small>
                  </span>
                </li>
              ))}
            </ul>
            <p role="status" className="ayuda">
              {resumenBusqueda(items.length, total)}
            </p>
          </>
        )
      }
    </Bloque>
  )
}

function BuscarPrenda() {
  const [texto, setTexto] = useState('')
  const [buscado, setBuscado] = useState('')
  const cats = useCargar(() => categorias.listar(), 'categorias')
  return (
    <section className="bloque" aria-labelledby="t-buscar">
      <h2 id="t-buscar">Buscar una prenda</h2>
      <form
        role="search"
        className="busca-grande"
        onSubmit={(e) => {
          e.preventDefault()
          setBuscado(texto.trim())
        }}
      >
        <label className="solo-lector" htmlFor="i-q">
          SKU o nombre
        </label>
        <input
          id="i-q"
          type="search"
          autoComplete="off"
          placeholder="SKU o nombre (ej.: jean)"
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value)
            if (!e.target.value) setBuscado('') // al borrar vuelven las categorías
          }}
        />
        <button className="btn" type="submit">
          Buscar
        </button>
      </form>
      {buscado ? (
        <Halladas q={buscado} />
      ) : (
        <>
          <p className="ayuda">Verás su precio, sus tallas y cuánto hay. También puedes mirar por categoría:</p>
          <Bloque bloque={cats} que="las categorías" filas={2}>
            {(lista) => (
              <ul className="por-categoria">
                {lista.map((c) => (
                  <li key={c.id}>
                    <Link to={`/productos?categoria_id=${c.id}`}>
                      <Prenda categoria={c.nombre} nombre={/accesorio/i.test(c.nombre) ? 'gorra' : undefined} tono={AZUL_MEZCLILLA} />
                      {c.nombre}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
        </>
      )}
    </section>
  )
}

function InicioVendedor({ nombre }) {
  const promos = useCargar(() => promociones.vigentes(), 'promociones')
  const lista = promos.datos ?? []
  return (
    <section className="pantalla" aria-labelledby="t-inicio">
      <div className="escaparate">
        <div className="cabecera">
          <h1 id="t-inicio">Hola, {nombre}</h1>
          <nav className="acciones" aria-label="Tareas de hoy">
            <Tarea a="/ventas/nueva" icono="venta" principal grande>
              Nueva venta
            </Tarea>
            <Tarea a="/ventas" icono="devolucion" grande>
              Registrar devolución
            </Tarea>
          </nav>
        </div>
        <div className="repisa solo">
          <div className="titulo-riel">
            <h2 id="t-promos">
              Promociones vigentes <span className="nota">Se aplican solas al vender.</span>
            </h2>
            <Link to="/promociones">{lista.length > COLGADAS ? `Ver las ${lista.length} promociones` : 'Ver promociones'}</Link>
          </div>
          <div className="barra-riel" />
          <Bloque bloque={promos} que="las promociones" filas={3}>
            {() =>
              lista.length === 0 ? (
                <div className="sin-alertas">
                  <PerchaVacia />
                  <p>Hoy no hay promociones. Cuando el administrador active una, aparecerá colgada aquí y se aplicará sola al vender.</p>
                </div>
              ) : (
                <ul className="promos" aria-labelledby="t-promos">
                  {lista.slice(0, COLGADAS).map((p) => (
                    <li key={p.id}>
                      <Etiqueta hilo={!p.categoria}>
                        <p className="pct">
                          {porcentaje(p.descuento_pct)}
                          <small>%</small>
                        </p>
                        <h3>{p.nombre}</h3>
                        <p className="aplica">{p.categoria?.nombre ?? 'Toda la tienda'}</p>
                        <p className="etq-pie">Hasta el {fechaDia(p.fecha_fin)}</p>
                      </Etiqueta>
                    </li>
                  ))}
                </ul>
              )
            }
          </Bloque>
        </div>
      </div>
      <div className="dos-paneles">
        <BuscarPrenda />
        <VentasRecientes conDevolver />
      </div>
    </section>
  )
}

export default function Inicio() {
  useTitulo('Inicio')
  const { usuario, esAdministrador } = useSesion()
  const nombre = usuario.nombre.trim().split(/\s+/)[0]
  return esAdministrador ? <InicioAdministrador nombre={nombre} /> : <InicioVendedor nombre={nombre} />
}
