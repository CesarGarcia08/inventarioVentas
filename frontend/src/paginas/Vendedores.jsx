import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { vendedores } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { leerPagina, useCargar, useEnvio, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

export default function Vendedores() {
  useTitulo('Vendedores')
  const [parametros, setParametros] = useSearchParams()
  const ubicacion = useLocation()
  const activo = parametros.get('activo') ?? ''
  const pagina = leerPagina(parametros)
  const lista = useCargar(() => vendedores.listar({ activo, pagina, tamano: TAMANO }), `${activo}|${pagina}`)
  const navegar = useNavigate()
  // El aviso vale para la lista en que salió: al filtrar, cambiar de página o recargar ya no se muestra.
  const vista = `${activo}|${pagina}`
  const [hecho, setHecho] = useState(() => ({ vista, texto: ubicacion.state?.aviso }))
  const { enviando, error, enviar, limpiar } = useEnvio()
  const aviso = hecho.vista === vista ? hecho.texto : null
  const trajoAviso = Boolean(ubicacion.state?.aviso)
  useEffect(() => {
    if (trajoAviso) navegar({ search: ubicacion.search }, { replace: true, state: null })
  }, [trajoAviso, navegar, ubicacion.search])
  useEffect(() => limpiar(), [vista, limpiar])

  async function alternar(v) {
    setHecho({ vista, texto: null })
    const guardado = await enviar(() => vendedores.cambiar(v.id, { activo: !v.activo }))
    if (guardado) {
      setHecho({ vista, texto: guardado.activo ? `${guardado.nombre} ya puede entrar de nuevo.` : `${guardado.nombre} ya no puede entrar. Su historial se conserva.` })
      lista.recargar()
    }
  }

  return (
    <section className="pantalla" aria-labelledby="t-vend">
      <Encabezado id="t-vend" titulo="Vendedores">
        <Link className="btn" to="/vendedores/nuevo">
          Nuevo vendedor
        </Link>
      </Encabezado>
      {aviso && !error && <Aviso tipo="ok">{aviso}</Aviso>}
      <AvisoError error={error} titulo="No se cambió el estado" />
      <div className="filtros tarjeta">
        <div className="campo">
          <label htmlFor="vd-estado">Estado</label>
          <select id="vd-estado" value={activo} onChange={(e) => setParametros(e.target.value ? { activo: e.target.value } : {})}>
            <option value="">Todos</option>
            <option value="true">Solo activos</option>
            <option value="false">Solo inactivos</option>
          </select>
        </div>
      </div>
      {lista.cargando && <Cargando texto="Cargando vendedores…" columnas={4} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="vendedores" />
      )}
      {lista.datos && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={activo ? 'No hay vendedores con ese estado' : 'Todavía no hay vendedores'}
          texto={activo ? 'Prueba con otro estado.' : 'Crea el primero para que pueda entrar y registrar ventas.'}
        />
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de vendedores">
            <caption>
              {lista.datos.total} {lista.datos.total === 1 ? 'vendedor' : 'vendedores'}
            </caption>
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Correo</th>
                <th scope="col">Estado</th>
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.items.map((v) => {
                const apagado = v.activo ? '' : 'inactivo'
                return (
                  <tr key={v.id}>
                    <th scope="row" className={apagado}>{v.nombre}</th>
                    <td className={apagado}>{v.email}</td>
                    <td>{v.activo ? 'Activo' : <span className="etiqueta-estado">Inactivo</span>}</td>
                    <td className="acciones">
                      <Link to={`/vendedores/${v.id}/editar`} aria-label={`Editar a ${v.nombre}`}>
                        Editar
                      </Link>{' '}
                      <button className="boton-enlace" type="button" disabled={enviando} onClick={() => alternar(v)} aria-label={`${v.activo ? 'Desactivar' : 'Reactivar'} a ${v.nombre}`}>
                        {v.activo ? 'Desactivar' : 'Reactivar'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="vendedor" plural="vendedores" />
        </>
      )}
    </section>
  )
}
