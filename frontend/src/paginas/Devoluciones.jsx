import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { devoluciones } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { aEntero, camposDeError } from '../utilidades/errores.js'
import { dinero, fechaHora } from '../utilidades/formato.js'
import { claveDeFiltros, leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

function FormularioFiltros({ inicial, errorVenta, alFiltrar }) {
  const [venta, setVenta] = useState(inicial)
  const [local, setLocal] = useState(null)
  const error = local ?? errorVenta
  return (
    <form
      className="filtros tarjeta"
      aria-label="Filtrar devoluciones"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        const texto = venta.trim()
        if (texto && aEntero(texto) === null) return setLocal('Escribe el número de la venta, solo dígitos.')
        setLocal(null)
        alFiltrar(texto)
      }}
    >
      <div className="campo">
        <label htmlFor="df-v">Venta n.º</label>
        <input
          id="df-v"
          type="text"
          inputMode="numeric"
          autoComplete="off"
          value={venta}
          onChange={(e) => setVenta(e.target.value)}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={error ? 'df-v-error' : undefined}
        />
        {error && <span className="error-campo" id="df-v-error">Error: {error}</span>}
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Filtrar
        </button>
      </div>
    </form>
  )
}

export default function Devoluciones() {
  const [parametros, setParametros] = useSearchParams()
  const ventaId = parametros.get('venta_id') ?? ''
  const pagina = leerPagina(parametros)
  useTitulo('Devoluciones')
  const lista = useCargar(() => devoluciones.listar({ venta_id: ventaId, pagina, tamano: TAMANO }), `${ventaId}|${pagina}`)
  const campos = camposDeError(lista.error)

  return (
    <section className="pantalla" aria-labelledby="t-devs">
      <div className="cabecera">
        <h1 id="t-devs">Devoluciones</h1>
        <div className="acciones">
          <Link className="btn btn-sec" to="/ventas">
            Buscar una venta para devolver
          </Link>
        </div>
      </div>
      <FormularioFiltros key={claveDeFiltros(parametros)} inicial={ventaId} errorVenta={campos.venta_id} alFiltrar={(v) => setParametros(v ? { venta_id: v } : {})} />
      {lista.cargando && <Cargando texto="Cargando devoluciones…" columnas={6} />}
      {lista.error && lista.error.estado === 422 && <AvisoError error={lista.error} titulo="Revisa el filtro" camposMostrados={['venta_id']} />}
      {lista.error && lista.error.estado !== 422 && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="devoluciones" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={ventaId ? `La venta #${ventaId} no tiene devoluciones` : 'Todavía no hay devoluciones'}
          texto={ventaId ? 'Revisa el número de la venta o quita el filtro.' : 'Se registran desde el detalle de una venta.'}
        >
          {ventaId && (
            <button className="btn btn-sec" type="button" onClick={() => setParametros({})}>
              Quitar filtro
            </button>
          )}
          <Link className="btn" to="/ventas">
            Ir a ventas
          </Link>
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de devoluciones">
            <caption>
              Devoluciones <span className="ayuda">La más reciente primero</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">N.º</th>
                <th scope="col">Fecha</th>
                <th scope="col">Venta</th>
                <th scope="col">Registrada por</th>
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
                  <td>
                    <Link to={`/ventas/${d.venta_id}`}>Venta #{d.venta_id}</Link>
                  </td>
                  <td>{d.usuario.nombre}</td>
                  <td className="libre">{d.motivo}</td>
                  <td className="num">{dinero(d.monto_reembolso)}</td>
                </tr>
              ))}
            </tbody>
          </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="devolución" plural="devoluciones" />
        </>
      )}
    </section>
  )
}
