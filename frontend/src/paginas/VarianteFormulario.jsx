import { useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { productos, variantes } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { aEntero, camposDeError } from '../utilidades/errores.js'
import { useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const CAMPOS = ['sku', 'talla', 'color', 'stock_minimo', 'stock_inicial']
const POR_CODIGO = { SKU_DUPLICADO: 'sku', VARIANTE_DUPLICADA: 'talla' }

// Crear (ruta /productos/:id/variantes/nueva) o editar (ruta /variantes/:id/editar).
function Formulario({ producto, variante }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const editando = Boolean(variante)
  const [valores, setValores] = useState({
    sku: variante?.sku ?? '',
    talla: variante?.talla ?? '',
    color: variante?.color ?? '',
    stock_minimo: variante ? String(variante.stock_minimo) : '0',
    stock_inicial: '0',
  })
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => setValores((v) => ({ ...v, [campo]: e.target.value }))

  async function guardar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!valores.sku.trim()) faltan.sku = 'Escribe el SKU.'
    if (!valores.talla.trim()) faltan.talla = 'Escribe la talla.'
    if (!valores.color.trim()) faltan.color = 'Escribe el color.'
    const minimo = aEntero(valores.stock_minimo)
    if (minimo === null) faltan.stock_minimo = 'Escribe un número entero, 0 o mayor.'
    const inicial = editando ? 0 : aEntero(valores.stock_inicial)
    if (inicial === null) faltan.stock_inicial = 'Escribe un número entero, 0 o mayor.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = {
      sku: valores.sku.trim(),
      talla: valores.talla.trim(),
      color: valores.color.trim(),
      stock_minimo: minimo,
    }
    const guardada = await enviar(() =>
      editando ? variantes.cambiar(variante.id, cuerpo) : productos.crearVariante(producto.id, { ...cuerpo, stock_inicial: inicial }),
    )
    if (guardada) {
      navegar(`/productos/${producto.id}`, { state: { aviso: editando ? 'Variante actualizada.' : 'Variante guardada.' } })
    }
  }

  const campos = { ...camposDeError(error, POR_CODIGO), ...locales }
  const titulo = editando ? `Editar variante ${variante.sku}` : `Nueva variante de ${producto.nombre}`

  return (
    <section className="pantalla" aria-labelledby="t-vform">
      <Encabezado id="t-vform" titulo={titulo} migas={<><Link to="/productos">Productos</Link> / <Link to={`/productos/${producto.id}`}>{producto.nombre}</Link> / {editando ? variante.sku : 'Nueva variante'}</>} />
      <AvisoError error={error} titulo="No se guardó la variante" camposMostrados={CAMPOS} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo
          id="v-sku"
          etiqueta="SKU (código de la variante)"
          requerido
          error={campos.sku}
          ayuda="Se guarda en mayúsculas y sin espacios a los lados. Ejemplo: JEAN-32-NEG."
        >
          {(p) => <input {...p} className="sku" type="text" maxLength={40} value={valores.sku} onChange={poner('sku')} />}
        </Campo>
        <div className="rejilla-2">
          <Campo id="v-talla" etiqueta="Talla" requerido error={campos.talla}>
            {(p) => <input {...p} type="text" maxLength={20} value={valores.talla} onChange={poner('talla')} />}
          </Campo>
          <Campo id="v-color" etiqueta="Color" requerido error={campos.color}>
            {(p) => <input {...p} type="text" maxLength={30} value={valores.color} onChange={poner('color')} />}
          </Campo>
        </div>
        <Campo
          id="v-min"
          etiqueta="Stock mínimo"
          error={campos.stock_minimo}
          ayuda="Cuando el stock llegue a este número, la variante se marca como “Stock bajo”."
        >
          {(p) => <input {...p} type="number" min="0" step="1" style={{ maxWidth: '10rem' }} value={valores.stock_minimo} onChange={poner('stock_minimo')} />}
        </Campo>
        {editando ? (
          <Aviso tipo="info">
            Stock actual: <strong style={{ display: 'inline' }}>{variante.stock} {variante.stock === 1 ? 'unidad' : 'unidades'}</strong>. Aquí no se cambia: usa{' '}
            <Link to={`/inventario/ajustes?variante=${variante.id}`}>Ajustar inventario</Link> o registra una compra.
          </Aviso>
        ) : (
          <Campo
            id="v-ini"
            etiqueta="Stock inicial (opcional)"
            error={campos.stock_inicial}
            ayuda="Si es mayor que 0, queda registrado como un movimiento “Inventario inicial”."
          >
            {(p) => <input {...p} type="number" min="0" step="1" style={{ maxWidth: '10rem' }} value={valores.stock_inicial} onChange={poner('stock_inicial')} />}
          </Campo>
        )}
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Guardar variante'}
          </button>
          <Link className="btn btn-sec" to={`/productos/${producto.id}`}>
            Cancelar
          </Link>
        </div>
      </form>
    </section>
  )
}

export default function VarianteFormulario() {
  useTitulo('Variante')
  const { id } = useParams()
  const { pathname } = useLocation()
  const esEdicion = pathname.startsWith('/variantes/')
  const cargado = useCargar(async () => {
    if (esEdicion) {
      const variante = await variantes.obtener(id)
      return { variante, producto: variante.producto }
    }
    return { variante: null, producto: await productos.obtener(id) }
  }, `${esEdicion}-${id}`)

  if (cargado.cargando) return <Cargando texto="Cargando el formulario…" filas={3} columnas={2} />
  if (cargado.error) return <ErrorCarga error={cargado.error} alReintentar={cargado.recargar} />
  return <Formulario key={`${esEdicion}-${id}`} producto={cargado.datos.producto} variante={cargado.datos.variante} />
}
