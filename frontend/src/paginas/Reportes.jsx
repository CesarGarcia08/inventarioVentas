import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { categorias, reportes } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import { BarrasGanancia, BarrasHorizontales, GraficoNeto } from '../componentes/Graficos.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { hoyPanama, primerDiaDelMes, rangosRapidos } from '../utilidades/fechas.js'
import { dinero, fechaDia } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'

// El formulario se vuelve a crear cuando cambia el período de la dirección, así siempre muestra lo que dice la URL.
function FormularioFechas({ inicial, errores, alFiltrar }) {
  const [desde, setDesde] = useState(inicial.desde)
  const [hasta, setHasta] = useState(inicial.hasta)
  return (
    <form
      aria-label="Período de los reportes"
      onSubmit={(e) => {
        e.preventDefault()
        alFiltrar({ desde, hasta })
      }}
    >
      <div className="campo">
        <label htmlFor="r-desde">Desde</label>
        <input id="r-desde" type="date" value={desde} onChange={(e) => setDesde(e.target.value)} aria-invalid={errores.desde ? 'true' : undefined} aria-describedby={errores.desde ? 'r-desde-error' : undefined} />
        {errores.desde && <span className="error-campo" id="r-desde-error">Error: {errores.desde}</span>}
      </div>
      <div className="campo">
        <label htmlFor="r-hasta">Hasta</label>
        <input id="r-hasta" type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} aria-invalid={errores.hasta ? 'true' : undefined} aria-describedby={errores.hasta ? 'r-hasta-error' : undefined} />
        {errores.hasta && <span className="error-campo" id="r-hasta-error">Error: {errores.hasta}</span>}
      </div>
      <button className="btn" type="submit">
        Ver período
      </button>
    </form>
  )
}

const sinMovimiento = (dias) => dias.every((d) => d.num_ventas === 0 && d.ventas_total === '0.00' && d.devoluciones_total === '0.00')

function VentasPorDia({ periodo, bloque }) {
  const { datos, error } = bloque
  return (
    <section className="bloque" aria-labelledby="r-ventas">
      <h2 id="r-ventas">Ventas por día</h2>
      <p className="ayuda">
        Del {fechaDia(periodo.desde)} al {fechaDia(periodo.hasta)}. El neto es lo vendido menos lo devuelto.
      </p>
      {bloque.cargando && <Cargando texto="Cargando ventas por día…" filas={3} columnas={4} />}
      {error && error.estado === 422 && <AvisoError error={error} titulo="Revisa las fechas" camposMostrados={['desde', 'hasta']} />}
      {error && error.estado !== 422 && <ErrorCarga error={error} alReintentar={bloque.recargar} />}
      {datos && (
        <>
          <div className="reporte-dias">
            <dl className="libro" aria-label="Totales del período">
              <div>
                <dt>Ventas</dt>
                <dd>{dinero(datos.totales.ventas_total)}</dd>
              </div>
              <div>
                <dt>Devoluciones</dt>
                <dd>{dinero(datos.totales.devoluciones_total)}</dd>
              </div>
              <div className={`principal-cifra${datos.totales.neto.startsWith('-') ? ' cifra-negativa' : ''}`}>
                <dt>Neto</dt>
                <dd>
                  {dinero(datos.totales.neto)}
                  {datos.totales.neto.startsWith('-') && <small>Se devolvió más de lo que se vendió</small>}
                </dd>
              </div>
              <div>
                <dt>Número de ventas</dt>
                <dd>{datos.totales.num_ventas}</dd>
              </div>
            </dl>
            {datos.dias.length === 0 || sinMovimiento(datos.dias) ? (
              <EstadoVacio titulo="Sin ventas ni devoluciones en este período" texto="Prueba con otras fechas o con uno de los accesos rápidos." />
            ) : (
              <GraficoNeto dias={datos.dias} />
            )}
          </div>
          {datos.dias.length > 0 && (
            <details className="tabla-alterna">
              <summary>Ver datos en tabla</summary>
              <Tabla etiqueta="Ventas por día, en tabla" compacta>
                <caption>Ventas por día</caption>
                <thead>
                  <tr>
                    <th scope="col">Fecha</th>
                    <th scope="col" className="num">Ventas</th>
                    <th scope="col" className="num">Devoluciones</th>
                    <th scope="col" className="num">Neto</th>
                    <th scope="col" className="num">N.º de ventas</th>
                  </tr>
                </thead>
                <tbody>
                  {datos.dias.map((d) => (
                    <tr key={d.fecha}>
                      <th scope="row">{fechaDia(d.fecha)}</th>
                      <td className="num">{dinero(d.ventas_total)}</td>
                      <td className="num">{dinero(d.devoluciones_total)}</td>
                      <td className="num">{dinero(d.neto)}</td>
                      <td className="num">{d.num_ventas}</td>
                    </tr>
                  ))}
                </tbody>
              </Tabla>
            </details>
          )}
        </>
      )}
    </section>
  )
}

function Ganancia({ periodo, bloque }) {
  const { datos, error } = bloque
  const negativa = datos?.totales.ganancia.startsWith('-')
  return (
    <section className="bloque" aria-labelledby="r-ganancia">
      <h2 id="r-ganancia">Ganancia</h2>
      <p className="ayuda">
        Del {fechaDia(periodo.desde)} al {fechaDia(periodo.hasta)}. Lo que se vendió, sin ITBMS, menos lo que costaron esas prendas. Ya descuenta las devoluciones.
      </p>
      <p className="ayuda">No incluye otros gastos de la tienda ni prendas dañadas o perdidas.</p>
      {bloque.cargando && <Cargando texto="Cargando la ganancia…" filas={3} columnas={4} />}
      {error && error.estado === 422 && <AvisoError error={error} titulo="Revisa las fechas" camposMostrados={['desde', 'hasta']} />}
      {error && error.estado !== 422 && <ErrorCarga error={error} alReintentar={bloque.recargar} />}
      {datos && (
        <>
          <dl className="cifras" aria-label="Cifras de la ganancia">
            <div>
              <dt>Ingresos sin ITBMS</dt>
              <dd>{dinero(datos.totales.ingresos)}</dd>
            </div>
            <div>
              <dt>Costo de lo vendido</dt>
              <dd>{dinero(datos.totales.costo)}</dd>
            </div>
            <div className={negativa ? 'cifra-negativa' : undefined}>
              <dt>Ganancia</dt>
              <dd>
                {dinero(datos.totales.ganancia)}
                {negativa && <small>Pérdida: se devolvió más de lo que se ganó</small>}
              </dd>
            </div>
          </dl>
          {datos.productos.length === 0 ? (
            <EstadoVacio titulo="Sin ganancia que mostrar en este período" texto="No hubo ventas ni devoluciones. Prueba con otras fechas o con uno de los accesos rápidos." />
          ) : (
            <>
              <h3 className="solo-lector">Ganancia por producto</h3>
              <p className="ayuda">Se muestran hasta 10, de mayor a menor ganancia. Las cifras de arriba suman todos los productos.</p>
              <BarrasGanancia
                etiqueta="Ganancia por producto"
                filas={datos.productos}
              />
              <details className="tabla-alterna">
                <summary>Ver datos en tabla</summary>
                <Tabla etiqueta="Ganancia por producto, en tabla" compacta>
                  <caption>Ganancia por producto</caption>
                  <thead>
                    <tr>
                      <th scope="col">Producto</th>
                      <th scope="col" className="num">Unidades</th>
                      <th scope="col" className="num">Ingresos sin ITBMS</th>
                      <th scope="col" className="num">Costo</th>
                      <th scope="col" className="num">Ganancia</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datos.productos.map((p) => (
                      <tr key={p.producto_id}>
                        <th scope="row" className="libre">{p.producto}</th>
                        <td className="num">{p.unidades}</td>
                        <td className="num">{dinero(p.ingresos)}</td>
                        <td className="num">{dinero(p.costo)}</td>
                        <td className="num">{dinero(p.ganancia)}</td>
                      </tr>
                    ))}
                  </tbody>
                </Tabla>
              </details>
            </>
          )}
        </>
      )}
    </section>
  )
}

function MasVendidos({ agrupar, categoria, lista, bloque, alCambiar, enlaceAgrupar }) {
  const { datos, error } = bloque
  const porProducto = agrupar === 'producto'
  const conocida = lista.some((c) => String(c.id) === categoria)
  return (
    <section className="bloque" aria-labelledby="r-mas">
      <h2 id="r-mas">Más vendidos</h2>
      <p className="ayuda">Unidades vendidas menos las devueltas en el período. Se muestran los 10 primeros, y solo los que quedan por encima de cero.</p>
      <div className="controles-bloque">
        <nav className="pestanas" aria-label="Agrupar los más vendidos">
          <Link to={enlaceAgrupar('producto')} aria-current={porProducto ? 'true' : undefined}>
            Por producto
          </Link>
          <Link to={enlaceAgrupar('talla')} aria-current={!porProducto ? 'true' : undefined}>
            Por talla
          </Link>
        </nav>
        <div className="campo">
          <label htmlFor="r-categoria" className="solo-lector">Categoría</label>
          <select id="r-categoria" value={categoria} onChange={(e) => alCambiar(e.target.value)}>
            <option value="">Todas las categorías</option>
            {categoria && !conocida && <option value={categoria}>Categoría n.º {categoria}</option>}
            {lista.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </div>
      </div>
      {bloque.cargando && <Cargando texto="Cargando los más vendidos…" filas={4} columnas={3} />}
      {error && error.estado === 422 && <AvisoError error={error} titulo="Revisa los filtros" camposMostrados={['desde', 'hasta']} />}
      {error && error.estado !== 422 && <ErrorCarga error={error} alReintentar={bloque.recargar} />}
      {datos && datos.items.length === 0 && (
        <EstadoVacio
          titulo="Nada vendido en este período"
          texto={datos.categoria ? `No hay ventas netas de ${datos.categoria.nombre} entre esas fechas.` : 'No hay ventas netas entre esas fechas.'}
        />
      )}
      {datos && datos.items.length > 0 && (
        <>
          {datos.categoria && <p className="ayuda">Categoría: <strong>{datos.categoria.nombre}</strong></p>}
          <BarrasHorizontales
            etiqueta={porProducto ? 'Unidades netas por producto' : 'Unidades netas por talla'}
            filas={datos.items.map((i) => ({
              clave: porProducto ? `producto-${i.producto_id}` : `talla-${i.clave}`,
              nombre: i.clave,
              detalle: porProducto ? `n.º ${i.producto_id}` : null,
              unidades: i.unidades,
            }))}
          />
          <details className="tabla-alterna">
            <summary>Ver datos en tabla</summary>
            <Tabla etiqueta={porProducto ? 'Más vendidos por producto' : 'Más vendidos por talla'} compacta>
              <caption>{porProducto ? 'Más vendidos por producto' : 'Más vendidos por talla'}</caption>
              <thead>
                <tr>
                  <th scope="col" className="num">Puesto</th>
                  <th scope="col">{porProducto ? 'Producto' : 'Talla'}</th>
                  {porProducto && <th scope="col" className="num">Producto n.º</th>}
                  <th scope="col" className="num">Unidades netas</th>
                </tr>
              </thead>
              <tbody>
                {datos.items.map((i, n) => (
                  <tr key={porProducto ? `producto-${i.producto_id}` : `talla-${i.clave}`}>
                    <td className="num">{n + 1}</td>
                    <th scope="row" className="libre">{i.clave}</th>
                    {porProducto && <td className="num">{i.producto_id}</td>}
                    <td className="num">{i.unidades}</td>
                  </tr>
                ))}
              </tbody>
            </Tabla>
          </details>
        </>
      )}
    </section>
  )
}

function ValorInventario() {
  const bloque = useCargar(() => reportes.valorInventario(), 'valor')
  const { datos, error } = bloque
  return (
    <section className="bloque tira" aria-labelledby="r-valor">
      <div className="tira-titulo">
        <h2 id="r-valor">Valor del inventario</h2>
        <p className="ayuda">Es el valor de hoy, con el stock y los precios actuales. No cambia con las fechas de arriba.</p>
      </div>
      {bloque.cargando && <Cargando texto="Cargando el valor del inventario…" filas={2} columnas={2} />}
      {error && <ErrorCarga error={error} alReintentar={bloque.recargar} />}
      {datos && datos.variantes === 0 && <EstadoVacio titulo="Todavía no hay variantes" texto="Cuando haya prendas con stock, aquí verás cuánto valen." />}
      {datos && datos.variantes > 0 && (
        <dl className="cifras" aria-label="Cifras del inventario">
          <div>
            <dt>Valor a precio de costo</dt>
            <dd>{dinero(datos.valor_costo)}</dd>
          </div>
          <div>
            <dt>Valor a precio de venta</dt>
            <dd>{dinero(datos.valor_venta)}</dd>
          </div>
          <div>
            <dt>Unidades en stock</dt>
            <dd>{datos.unidades}</dd>
          </div>
          <div>
            <dt>Variantes</dt>
            <dd>{datos.variantes}</dd>
          </div>
        </dl>
      )}
    </section>
  )
}

export default function Reportes() {
  const [parametros, setParametros] = useSearchParams()
  useTitulo('Reportes')
  const hoy = useMemo(() => hoyPanama(), [])
  const periodo = {
    desde: parametros.get('desde') || primerDiaDelMes(hoy),
    hasta: parametros.get('hasta') || hoy,
  }
  const agrupar = parametros.get('agrupar') === 'talla' ? 'talla' : 'producto'
  const categoria = parametros.get('categoria') ?? ''
  const cats = useCargar(() => categorias.listar(), 'categorias')

  // Cada reporte carga y falla por separado; los 422 de fechas de cualquiera de los dos se muestran en su campo.
  const ventas = useCargar(() => reportes.ventasPorDia(periodo), `${periodo.desde}|${periodo.hasta}`)
  const mas = useCargar(
    () => reportes.masVendidos({ ...periodo, agrupar_por: agrupar, categoria_id: categoria }),
    `${periodo.desde}|${periodo.hasta}|${agrupar}|${categoria}`,
  )
  const gananciaBloque = useCargar(() => reportes.ganancia({ ...periodo, limite: 10 }), `ganancia|${periodo.desde}|${periodo.hasta}`)
  const erroresFechas = {}
  for (const bloque of [ventas, gananciaBloque, mas]) {
    const campos = camposDeError(bloque.error)
    for (const campo of ['desde', 'hasta']) if (campos[campo] && !erroresFechas[campo]) erroresFechas[campo] = campos[campo]
  }

  const enlace = (cambios) => {
    const siguiente = new URLSearchParams(parametros)
    for (const [clave, valor] of Object.entries(cambios)) {
      if (valor) siguiente.set(clave, valor)
      else siguiente.delete(clave)
    }
    const texto = siguiente.toString()
    return { search: texto ? `?${texto}` : '' }
  }
  const rapidos = rangosRapidos(hoy)

  return (
    <section className="pantalla" aria-labelledby="t-rep">
      <div className="cabecera">
        <h1 id="t-rep">Reportes</h1>
        <p className="nota-cabecera">Las fechas son de Panamá.</p>
      </div>
      <div className="periodo">
        <nav className="pestanas" aria-label="Accesos rápidos de fechas">
          {rapidos.map((r) => (
            <Link
              key={r.clave}
              to={enlace({ desde: r.desde, hasta: r.hasta })}
              aria-current={r.desde === periodo.desde && r.hasta === periodo.hasta ? 'true' : undefined}
            >
              {r.texto}
            </Link>
          ))}
        </nav>
        <FormularioFechas key={`${periodo.desde}|${periodo.hasta}`} inicial={periodo} errores={erroresFechas} alFiltrar={(v) => setParametros(enlaceBusqueda(parametros, v))} />
      </div>
      <VentasPorDia periodo={periodo} bloque={ventas} />
      <div className="lado-a-lado">
        <Ganancia periodo={periodo} bloque={gananciaBloque} />
        <MasVendidos
          bloque={mas}
          agrupar={agrupar}
          categoria={categoria}
          lista={cats.datos ?? []}
          alCambiar={(valor) => setParametros(new URLSearchParams(enlace({ categoria: valor }).search))}
          enlaceAgrupar={(valor) => enlace({ agrupar: valor === 'producto' ? '' : valor })}
        />
      </div>
      <ValorInventario />
    </section>
  )
}

function enlaceBusqueda(parametros, { desde, hasta }) {
  const siguiente = new URLSearchParams(parametros)
  if (desde) siguiente.set('desde', desde)
  else siguiente.delete('desde')
  if (hasta) siguiente.set('hasta', hasta)
  else siguiente.delete('hasta')
  return siguiente
}
