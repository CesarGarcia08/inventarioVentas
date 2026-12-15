import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ventas } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { dinero, fechaHora } from '../utilidades/formato.js'
import { claveDeFiltros, leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

function FormularioFiltros({ inicial, errorHasta, alFiltrar }) {
  const [filtro, setFiltro] = useState(inicial)
  const poner = (campo) => (e) => setFiltro((f) => ({ ...f, [campo]: e.target.value }))
  return (
    <form
      className="filtros tarjeta"
      aria-label="Filtrar ventas"
      onSubmit={(e) => {
        e.preventDefault()
        alFiltrar(filtro)
      }}
    >
      <div className="campo">
        <label htmlFor="vf-d">Desde</label>
        <input id="vf-d" type="date" value={filtro.desde} onChange={poner('desde')} />
      </div>
      <div className="campo">
        <label htmlFor="vf-h">Hasta</label>
        <input id="vf-h" type="date" value={filtro.hasta} onChange={poner('hasta')} aria-invalid={errorHasta ? 'true' : undefined} aria-describedby={errorHasta ? 'vf-h-error' : undefined} />
        {errorHasta && <span className="error-campo" id="vf-h-error">Error: {errorHasta}</span>}
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Filtrar
        </button>
      </div>
    </form>
  )
}

export default function Ventas() {
  const [parametros, setParametros] = useSearchParams()
  const desde = parametros.get('desde') ?? ''
  const hasta = parametros.get('hasta') ?? ''
  const pagina = leerPagina(parametros)
  useTitulo('Ventas')
  const hayFiltros = Boolean(desde || hasta)
  const lista = useCargar(() => ventas.listar({ desde, hasta, pagina, tamano: TAMANO }), `${desde}|${hasta}|${pagina}`)

  function filtrar(filtro) {
    const siguiente = {}
    for (const [clave, valor] of Object.entries(filtro)) if (valor) siguiente[clave] = valor
    setParametros(siguiente)
  }
  const campos = camposDeError(lista.error)

  return (
    <section className="pantalla" aria-labelledby="t-ventas">
      <div className="cabecera">
        <h1 id="t-ventas">Ventas</h1>
        <div className="acciones">
          <Link className="btn" to="/ventas/nueva">
            Nueva venta
          </Link>
        </div>
      </div>
      <FormularioFiltros key={claveDeFiltros(parametros)} inicial={{ desde, hasta }} errorHasta={campos.hasta} alFiltrar={filtrar} />
      {lista.cargando && <Cargando texto="Cargando ventas…" columnas={5} />}
      {lista.error && lista.error.estado === 422 && <AvisoError error={lista.error} titulo="Revisa los filtros" camposMostrados={['hasta']} />}
      {lista.error && lista.error.estado !== 422 && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="ventas" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={hayFiltros ? 'No hay ventas con esas fechas' : 'Todavía no hay ventas'}
          texto={hayFiltros ? 'Prueba con otro rango de fechas.' : 'Cuando registres la primera aparecerá aquí.'}
        >
          {hayFiltros && (
            <button className="btn btn-sec" type="button" onClick={() => setParametros({})}>
              Quitar filtros
            </button>
          )}
          <Link className="btn" to="/ventas/nueva">
            Nueva venta
          </Link>
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de ventas">
            <caption>
              Ventas <span className="ayuda">La más reciente primero</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">N.º</th>
                <th scope="col">Fecha</th>
                <th scope="col">Vendedor</th>
                <th scope="col" className="num">Descuento</th>
                <th scope="col" className="num">Total</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.items.map((v) => (
                <tr key={v.id}>
                  <th scope="row">
                    <Link to={`/ventas/${v.id}`}>#{v.id}</Link>
                  </th>
                  <td>{fechaHora(v.fecha)}</td>
                  <td>{v.usuario.nombre}</td>
                  <td className="num">{dinero(v.descuento_total)}</td>
                  <td className="num">{dinero(v.total)}</td>
                </tr>
              ))}
            </tbody>
          </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="venta" plural="ventas" />
        </>
      )}
    </section>
  )
}
