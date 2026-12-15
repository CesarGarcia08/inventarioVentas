import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { proveedores } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import { claveDeFiltros, leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

function FormularioFiltros({ inicial, alFiltrar }) {
  const [estado, setEstado] = useState(inicial)
  return (
    <form
      className="filtros tarjeta"
      aria-label="Filtrar proveedores"
      onSubmit={(e) => {
        e.preventDefault()
        alFiltrar(estado)
      }}
    >
      <div className="campo">
        <label htmlFor="pf-act">Estado</label>
        <select id="pf-act" value={estado} onChange={(e) => setEstado(e.target.value)}>
          <option value="">Todos</option>
          <option value="true">Solo activos</option>
          <option value="false">Solo inactivos</option>
        </select>
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Filtrar
        </button>
      </div>
    </form>
  )
}

export default function Proveedores() {
  const [parametros, setParametros] = useSearchParams()
  const ubicacion = useLocation()
  const activo = parametros.get('activo') ?? ''
  const pagina = leerPagina(parametros)
  useTitulo('Proveedores')
  const lista = useCargar(() => proveedores.listar({ activo, pagina, tamano: TAMANO }), `${activo}|${pagina}`)

  return (
    <section className="pantalla" aria-labelledby="t-prov">
      {ubicacion.state?.aviso && <Aviso tipo="ok" titulo={ubicacion.state.aviso} />}
      <div className="cabecera">
        <h1 id="t-prov">Proveedores</h1>
        <div className="acciones">
          <Link className="btn" to="/proveedores/nuevo">
            Nuevo proveedor
          </Link>
        </div>
      </div>
      <FormularioFiltros key={claveDeFiltros(parametros)} inicial={activo} alFiltrar={(estado) => setParametros(estado ? { activo: estado } : {})} />
      {lista.cargando && <Cargando texto="Cargando proveedores…" columnas={4} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="proveedores" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={activo ? 'No hay proveedores con ese estado' : 'Todavía no hay proveedores'}
          texto={activo ? 'Prueba con otro estado.' : 'Registra el primero para poder anotar compras.'}
        >
          <Link className="btn" to="/proveedores/nuevo">
            Nuevo proveedor
          </Link>
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de proveedores">
              <caption>{lista.datos.total} {lista.datos.total === 1 ? 'proveedor' : 'proveedores'}</caption>
              <thead>
                <tr>
                  <th scope="col">Nombre</th>
                  <th scope="col">Contacto</th>
                  <th scope="col">Teléfono</th>
                  <th scope="col">Correo</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {lista.datos.items.map((p) => {
                  const apagado = p.activo ? '' : 'inactivo'
                  return (
                    <tr key={p.id}>
                      <th scope="row" className={apagado}>{p.nombre}</th>
                      <td className={apagado}>{p.contacto ?? '—'}</td>
                      <td className={apagado}>{p.telefono ?? '—'}</td>
                      <td className={apagado}>{p.email ?? '—'}</td>
                      <td>{p.activo ? 'Activo' : <span className="etiqueta-estado">Inactivo</span>}</td>
                      <td className="acciones">
                        <Link to={`/proveedores/${p.id}/editar`} state={{ proveedor: p }} aria-label={`Editar a ${p.nombre}`}>
                          Editar
                        </Link>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="proveedor" plural="proveedores" />
        </>
      )}
    </section>
  )
}
