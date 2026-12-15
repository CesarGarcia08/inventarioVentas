import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { compras, proveedores } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { dinero, fecha } from '../utilidades/formato.js'
import { cargarTodas, claveDeFiltros, leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

function FormularioFiltros({ inicial, proveedores: provs, errorHasta, alFiltrar }) {
  const [filtro, setFiltro] = useState(inicial)
  const poner = (campo) => (e) => setFiltro((f) => ({ ...f, [campo]: e.target.value }))
  return (
    <form
      className="filtros tarjeta"
      aria-label="Filtrar compras"
      onSubmit={(e) => {
        e.preventDefault()
        alFiltrar(filtro)
      }}
    >
      <div className="campo">
        <label htmlFor="cf-prov">Proveedor</label>
        <select id="cf-prov" value={filtro.proveedor_id} onChange={poner('proveedor_id')}>
          <option value="">Todos los proveedores</option>
          {provs.map((p) => (
            <option key={p.id} value={p.id}>
              {p.nombre}
            </option>
          ))}
        </select>
      </div>
      <div className="campo">
        <label htmlFor="cf-d">Desde</label>
        <input id="cf-d" type="date" value={filtro.desde} onChange={poner('desde')} />
      </div>
      <div className="campo">
        <label htmlFor="cf-h">Hasta</label>
        <input id="cf-h" type="date" value={filtro.hasta} onChange={poner('hasta')} aria-invalid={errorHasta ? 'true' : undefined} aria-describedby={errorHasta ? 'cf-h-error' : undefined} />
        {errorHasta && <span className="error-campo" id="cf-h-error">Error: {errorHasta}</span>}
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Filtrar
        </button>
      </div>
    </form>
  )
}

export default function Compras() {
  const [parametros, setParametros] = useSearchParams()
  const proveedorId = parametros.get('proveedor_id') ?? ''
  const desde = parametros.get('desde') ?? ''
  const hasta = parametros.get('hasta') ?? ''
  const pagina = leerPagina(parametros)
  useTitulo('Compras')
  const hayFiltros = Boolean(proveedorId || desde || hasta)

  const lista = useCargar(
    () => compras.listar({ proveedor_id: proveedorId, desde, hasta, pagina, tamano: TAMANO }),
    `${proveedorId}|${desde}|${hasta}|${pagina}`,
  )
  const provs = useCargar(() => cargarTodas(proveedores.listar), 'proveedores')

  function filtrar(filtro) {
    const siguiente = {}
    for (const [clave, valor] of Object.entries(filtro)) if (valor) siguiente[clave] = valor
    setParametros(siguiente)
  }
  const quitar = () => setParametros({})
  const campos = camposDeError(lista.error)

  return (
    <section className="pantalla" aria-labelledby="t-comp">
      <div className="cabecera">
        <h1 id="t-comp">Compras</h1>
        <div className="acciones">
          <Link className="btn" to="/compras/nueva">
            Nueva compra
          </Link>
        </div>
      </div>
      <FormularioFiltros
        key={claveDeFiltros(parametros)}
        inicial={{ proveedor_id: proveedorId, desde, hasta }}
        proveedores={provs.datos?.items ?? []}
        errorHasta={campos.hasta}
        alFiltrar={filtrar}
      />
      {lista.cargando && <Cargando texto="Cargando compras…" columnas={6} />}
      {lista.error && lista.error.estado === 422 && <AvisoError error={lista.error} titulo="Revisa los filtros" camposMostrados={['hasta']} />}
      {lista.error && lista.error.estado !== 422 && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="compras" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={hayFiltros ? 'No hay compras con esos filtros' : 'Todavía no hay compras'}
          texto={hayFiltros ? 'Prueba con otro proveedor o con otras fechas.' : 'Registra la primera cuando llegue mercancía.'}
        >
          {hayFiltros && (
            <button className="btn btn-sec" type="button" onClick={quitar}>
              Quitar filtros
            </button>
          )}
          <Link className="btn" to="/compras/nueva">
            Nueva compra
          </Link>
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de compras">
              <caption>
                Compras <span className="ayuda">La más reciente primero</span>
              </caption>
              <thead>
                <tr>
                  <th scope="col">N.º</th>
                  <th scope="col">Fecha</th>
                  <th scope="col">Proveedor</th>
                  <th scope="col">Documento</th>
                  <th scope="col">Registrada por</th>
                  <th scope="col" className="num">Total</th>
                </tr>
              </thead>
              <tbody>
                {lista.datos.items.map((c) => (
                  <tr key={c.id}>
                    <th scope="row">
                      <Link to={`/compras/${c.id}`}>#{c.id}</Link>
                    </th>
                    <td>{fecha(c.fecha)}</td>
                    <td>{c.proveedor.nombre}</td>
                    <td>{c.numero_documento ?? '—'}</td>
                    <td>{c.usuario.nombre}</td>
                    <td className="num">{dinero(c.total)}</td>
                  </tr>
                ))}
              </tbody>
            </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="compra" plural="compras" />
        </>
      )}
    </section>
  )
}
