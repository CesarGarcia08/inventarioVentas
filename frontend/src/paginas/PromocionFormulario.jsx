import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ErrorApi } from '../api/cliente.js'
import { categorias, promociones } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const CAMPOS = ['nombre', 'descuento_pct', 'fecha_inicio', 'fecha_fin', 'categoria_id']

function Formulario({ promocion, cats }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const editando = Boolean(promocion)
  const [valores, setValores] = useState({
    nombre: promocion?.nombre ?? '',
    descuento_pct: promocion?.descuento_pct ?? '',
    fecha_inicio: promocion?.fecha_inicio ?? '',
    fecha_fin: promocion?.fecha_fin ?? '',
    categoria_id: promocion?.categoria ? String(promocion.categoria.id) : '',
  })
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => setValores((v) => ({ ...v, [campo]: e.target.value }))

  async function guardar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!valores.nombre.trim()) faltan.nombre = 'Escribe el nombre de la promoción.'
    if (!valores.descuento_pct.trim()) faltan.descuento_pct = 'Escribe el porcentaje de descuento, por ejemplo 10 o 12.5.'
    if (!valores.fecha_inicio) faltan.fecha_inicio = 'Elige el primer día de la promoción.'
    if (!valores.fecha_fin) faltan.fecha_fin = 'Elige el último día de la promoción.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return

    const nuevos = {
      nombre: valores.nombre.trim(),
      descuento_pct: valores.descuento_pct.trim().replace(',', '.'),
      fecha_inicio: valores.fecha_inicio,
      fecha_fin: valores.fecha_fin,
      categoria_id: valores.categoria_id ? Number(valores.categoria_id) : null,
    }
    let cuerpo = nuevos
    if (editando) {
      // PATCH solo con lo que cambió: la API rechaza un cuerpo vacío.
      const antes = {
        nombre: promocion.nombre,
        descuento_pct: promocion.descuento_pct,
        fecha_inicio: promocion.fecha_inicio,
        fecha_fin: promocion.fecha_fin,
        categoria_id: promocion.categoria?.id ?? null,
      }
      cuerpo = Object.fromEntries(Object.entries(nuevos).filter(([campo, valor]) => (campo === 'descuento_pct' ? Number(valor) !== Number(antes[campo]) : valor !== antes[campo])))
      if (Object.keys(cuerpo).length === 0) {
        setLocales({ general: 'No hay cambios que guardar.' })
        return
      }
    } else if (nuevos.categoria_id === null) {
      // Al crear, "toda la tienda" es no enviar categoria_id.
      cuerpo = { ...nuevos }
      delete cuerpo.categoria_id
    }
    const guardada = await enviar(() => (editando ? promociones.cambiar(promocion.id, cuerpo) : promociones.crear(cuerpo)))
    if (guardada) navegar('/promociones', { state: { aviso: editando ? 'Cambios guardados.' : 'Promoción creada. Ya se aplica sola en las ventas mientras esté vigente.' } })
  }

  const campos = { ...camposDeError(error, error?.detalle?.recurso === 'categoria' ? { NO_ENCONTRADO: 'categoria_id' } : {}), ...locales }
  return (
    <section className="pantalla" aria-labelledby="t-pform">
      <Encabezado id="t-pform" titulo={editando ? 'Editar promoción' : 'Nueva promoción'} migas={<><Link to="/promociones">Promociones</Link> / {editando ? promocion.nombre : 'Nueva promoción'}</>} />
      {locales?.general && <Aviso tipo="info">{locales.general}</Aviso>}
      <AvisoError error={error} titulo="No se guardó la promoción" camposMostrados={CAMPOS} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo id="pr-nombre" etiqueta="Nombre" requerido error={campos.nombre}>
          {(p) => <input {...p} type="text" maxLength={100} autoComplete="off" value={valores.nombre} onChange={poner('nombre')} />}
        </Campo>
        <Campo id="pr-pct" etiqueta="Descuento (%)" requerido error={campos.descuento_pct} ayuda="Mayor que 0 y hasta 100, con hasta 2 decimales.">
          {(p) => <input {...p} type="text" inputMode="decimal" autoComplete="off" style={{ maxWidth: '10rem' }} value={valores.descuento_pct} onChange={poner('descuento_pct')} />}
        </Campo>
        <div className="rejilla-2">
          <Campo id="pr-ini" etiqueta="Primer día" requerido error={campos.fecha_inicio}>
            {(p) => <input {...p} type="date" value={valores.fecha_inicio} onChange={poner('fecha_inicio')} />}
          </Campo>
          <Campo id="pr-fin" etiqueta="Último día" requerido error={campos.fecha_fin} ayuda="Ese día todavía cuenta: la promoción dura hasta el final del día.">
            {(p) => <input {...p} type="date" value={valores.fecha_fin} onChange={poner('fecha_fin')} />}
          </Campo>
        </div>
        <Campo id="pr-cat" etiqueta="Aplica a" error={campos.categoria_id} ayuda="Con una categoría, solo a sus prendas; sin categoría, a toda la tienda.">
          {(p) => (
            <select {...p} value={valores.categoria_id} onChange={poner('categoria_id')}>
              <option value="">Toda la tienda (temporada)</option>
              {cats.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          )}
        </Campo>
        <p className="ayuda">
          Se aplica sola al confirmar una venta. Si a una prenda le corresponden varias promociones se usa la de mayor descuento, y ninguna baja el precio del costo.
        </p>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Crear promoción'}
          </button>
          <Link className="btn btn-sec" to="/promociones">
            Cancelar
          </Link>
        </div>
      </form>
    </section>
  )
}

const PAGINAS_MAX = 10 // 1000 promociones, el mismo tope de las demás listas

// La API no tiene GET /api/promociones/{id}: siempre se vuelve a leer del listado al abrir (nunca de datos pasados por la
// navegación, que pueden estar viejos). Si el listado es más largo que el tope y no aparece, no se afirma que no exista.
async function buscarPromocion(id) {
  let total = 0
  let vistas = 0
  for (let pagina = 1; pagina <= PAGINAS_MAX; pagina += 1) {
    const respuesta = await promociones.listar({ pagina, tamano: 100 })
    const encontrada = respuesta.items.find((p) => String(p.id) === id)
    if (encontrada) return { encontrada }
    total = respuesta.total
    vistas += respuesta.items.length
    if (vistas >= total || respuesta.items.length === 0) break
  }
  if (vistas < total) return { incompleta: true }
  throw new ErrorApi({ estado: 404, codigo: 'NO_ENCONTRADO', mensaje: 'La promoción no existe.', detalle: { recurso: 'promocion', id: Number(id) } })
}

export default function PromocionFormulario() {
  const { id } = useParams()
  useTitulo(id ? 'Editar promoción' : 'Nueva promoción')
  const cats = useCargar(() => categorias.listar(), 'categorias')
  const cargada = useCargar(async () => (id ? buscarPromocion(id) : { encontrada: null }), id ?? 'nueva')

  if (cargada.cargando || cats.cargando) return <Cargando texto="Cargando…" filas={3} columnas={2} />
  if (cargada.error) return <ErrorCarga error={cargada.error} alReintentar={cargada.recargar} />
  if (cats.error) return <ErrorCarga error={cats.error} alReintentar={cats.recargar} />
  if (cargada.datos.incompleta) {
    return (
      <Aviso tipo="info" titulo="No se pudo encontrar esta promoción">
        <span>
          La lista de promociones es muy larga y esta no apareció entre las primeras {PAGINAS_MAX * 100}, así que no podemos confirmar si existe.
        </span>
        <div className="botones">
          <Link className="btn" to="/promociones">
            Volver a la lista de promociones
          </Link>
        </div>
      </Aviso>
    )
  }
  return <Formulario key={id ?? 'nueva'} promocion={cargada.datos.encontrada} cats={cats.datos} />
}
