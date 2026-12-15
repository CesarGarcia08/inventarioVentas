import { useRef, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { promociones } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { comoErrorApi } from '../utilidades/errores.js'
import { fechaDia } from '../utilidades/formato.js'
import { leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20
const VISTAS = [
  ['todas', 'Todas', {}],
  ['vigentes', 'Vigentes hoy', { vigente: 'true' }],
  ['no-vigentes', 'No vigentes', { vigente: 'false' }],
]

function estadoDe(p) {
  if (p.vigente) return { clase: 'vigente', texto: 'Vigente' }
  if (p.activa) return { clase: 'bajo', texto: 'Fuera de fechas' }
  return { clase: 'ok', texto: 'Desactivada' }
}
const alcance = (p) => p.categoria?.nombre ?? 'Toda la tienda'

// El vendedor solo ve las vigentes de hoy: la venta las aplica sola, él no las elige.
function Vigentes() {
  useTitulo('Promociones vigentes')
  const lista = useCargar(() => promociones.vigentes(), 'vigentes')
  return (
    <section className="pantalla" aria-labelledby="t-prom">
      <div className="cabecera">
        <h1 id="t-prom">Promociones vigentes</h1>
      </div>
      <p className="ayuda">Se aplican solas al confirmar la venta. Si a una prenda le corresponden varias, se usa la de mayor descuento.</p>
      {lista.cargando && <Cargando texto="Cargando promociones…" columnas={4} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.length === 0 && (
        <EstadoVacio titulo="Hoy no hay promociones vigentes" texto="Las ventas de hoy se cobran al precio normal." />
      )}
      {lista.datos && lista.datos.length > 0 && (
        <Tabla etiqueta="Promociones vigentes">
          <caption>
            Vigentes hoy <span className="ayuda">La de mayor descuento primero</span>
          </caption>
          <thead>
            <tr>
              <th scope="col">Promoción</th>
              <th scope="col" className="num">Descuento</th>
              <th scope="col">Aplica a</th>
              <th scope="col">Hasta</th>
            </tr>
          </thead>
          <tbody>
            {lista.datos.map((p) => (
              <tr key={p.id}>
                <th scope="row" className="libre">{p.nombre}</th>
                <td className="num">{p.descuento_pct} %</td>
                <td>{alcance(p)}</td>
                <td>{fechaDia(p.fecha_fin)}</td>
              </tr>
            ))}
          </tbody>
        </Tabla>
      )}
    </section>
  )
}

function Administracion() {
  const [parametros] = useSearchParams()
  const vista = VISTAS.find(([clave]) => clave === parametros.get('ver')) ?? VISTAS[0]
  const pagina = leerPagina(parametros)
  useTitulo('Promociones')
  const lista = useCargar(() => promociones.listar({ ...vista[2], pagina, tamano: TAMANO }), `${vista[0]}|${pagina}`)
  const [cambiando, setCambiando] = useState(null)
  // Promociones ya cambiadas, que se muestran al instante sin volver a cargar (la tabla no se reemplaza por el esqueleto ni se pierde el foco).
  const [cambios, setCambios] = useState({ base: null, mapa: {} })
  const [error, setError] = useState(null)
  const ubicacion = useLocation()
  const [hecho, setHecho] = useState(ubicacion.state?.aviso ?? '')
  const bloqueo = useRef(false)

  async function alternar(p) {
    if (bloqueo.current) return
    bloqueo.current = true
    setCambiando(p.id)
    setError(null)
    setHecho('')
    try {
      const nueva = await promociones.cambiar(p.id, { activa: !p.activa })
      setCambios((c) => ({ base: lista.datos, mapa: { ...(c.base === lista.datos ? c.mapa : {}), [p.id]: nueva } }))
      setHecho(`Promoción «${p.nombre}» ${p.activa ? 'desactivada' : 'activada'}.`)
    } catch (fallo) {
      setError(comoErrorApi(fallo))
    } finally {
      bloqueo.current = false
      setCambiando(null)
    }
  }

  return (
    <section className="pantalla" aria-labelledby="t-prom">
      <div className="cabecera">
        <h1 id="t-prom">Promociones</h1>
        <div className="acciones">
          <Link className="btn" to="/promociones/nueva">
            Nueva promoción
          </Link>
        </div>
      </div>
      <nav className="pestanas" aria-label="Ver promociones">
        {VISTAS.map(([clave, texto]) => (
          <Link key={clave} to={{ search: clave === 'todas' ? '' : `?ver=${clave}` }} aria-current={clave === vista[0] ? 'true' : undefined}>
            {texto}
          </Link>
        ))}
      </nav>
      {hecho && <Aviso tipo="ok">{hecho}</Aviso>}
      <AvisoError error={error} titulo="No se pudo cambiar la promoción" />
      {lista.cargando && <Cargando texto="Cargando promociones…" columnas={6} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="promociones" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={vista[0] === 'todas' ? 'Todavía no hay promociones' : 'No hay promociones en esta vista'}
          texto={vista[0] === 'todas' ? 'Crea la primera: se aplica sola en las ventas mientras esté vigente.' : 'Prueba con otra vista.'}
        >
          <Link className="btn" to="/promociones/nueva">
            Nueva promoción
          </Link>
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de promociones" compacta>
            <caption>
              Promociones <span className="ayuda">La más reciente primero. Las promociones no se borran: se desactivan.</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">Promoción</th>
                <th scope="col" className="num">Descuento</th>
                <th scope="col">Aplica a</th>
                <th scope="col">Desde</th>
                <th scope="col">Hasta</th>
                <th scope="col">Estado</th>
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.items.map((original) => {
                const p = (cambios.base === lista.datos && cambios.mapa[original.id]) || original
                const estado = estadoDe(p)
                return (
                  <tr key={p.id} className={p.activa ? undefined : 'fila-inactiva'}>
                    <th scope="row" className="libre">{p.nombre}</th>
                    <td className="num">{p.descuento_pct} %</td>
                    <td>{alcance(p)}</td>
                    <td>{fechaDia(p.fecha_inicio)}</td>
                    <td>{fechaDia(p.fecha_fin)}</td>
                    <td>
                      <span className={`etiqueta-estado ${estado.clase}`}>{estado.texto}</span>
                    </td>
                    <td className="acciones">
                      <Link to={`/promociones/${p.id}/editar`} state={{ promocion: p }} aria-label={`Editar ${p.nombre}`}>
                        Editar
                      </Link>
                      <button
                        type="button"
                        className="boton-enlace"
                        aria-disabled={cambiando !== null ? 'true' : undefined}
                        aria-label={`${p.activa ? 'Desactivar' : 'Activar'} ${p.nombre}`}
                        onClick={() => alternar(p)}
                      >
                        {p.activa ? 'Desactivar' : 'Activar'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="promoción" plural="promociones" />
        </>
      )}
    </section>
  )
}

export default function Promociones() {
  const { esAdministrador } = useSesion()
  return esAdministrador ? <Administracion /> : <Vigentes />
}
