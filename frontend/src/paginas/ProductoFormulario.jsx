import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { categorias, productos } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import Campo, { CampoDinero } from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const CAMPOS = ['nombre', 'descripcion', 'categoria_id', 'precio_costo', 'precio_venta']

function Formulario({ producto, cats }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const editando = Boolean(producto)
  const [valores, setValores] = useState({
    nombre: producto?.nombre ?? '',
    categoria_id: producto ? String(producto.categoria.id) : '',
    descripcion: producto?.descripcion ?? '',
    precio_costo: producto?.precio_costo ?? '',
    precio_venta: producto?.precio_venta ?? '',
  })
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (valor) => setValores((v) => ({ ...v, [campo]: valor }))

  async function guardar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!valores.nombre.trim()) faltan.nombre = 'Escribe el nombre del producto.'
    if (!valores.categoria_id) faltan.categoria_id = 'Elige una categoría.'
    if (!valores.precio_costo.trim()) faltan.precio_costo = 'Escribe el costo de compra.'
    if (!valores.precio_venta.trim()) faltan.precio_venta = 'Escribe el precio de venta.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = {
      nombre: valores.nombre.trim(),
      descripcion: valores.descripcion.trim() || null,
      categoria_id: Number(valores.categoria_id),
      precio_costo: valores.precio_costo.trim(),
      precio_venta: valores.precio_venta.trim(),
    }
    const guardado = await enviar(() =>
      editando ? productos.cambiar(producto.id, cuerpo) : productos.crear(cuerpo),
    )
    if (guardado) {
      navegar(`/productos/${guardado.id}`, {
        state: { aviso: editando ? 'Cambios guardados.' : 'Producto guardado.' },
      })
    }
  }

  const campos = { ...camposDeError(error, { NO_ENCONTRADO: 'categoria_id' }), ...locales }
  if (error && error.codigo === 'NO_ENCONTRADO' && error.detalle?.recurso !== 'categoria') delete campos.categoria_id
  const nombrePagina = editando ? 'Editar producto' : 'Nuevo producto'

  return (
    <section className="pantalla" aria-labelledby="t-pform">
      <Encabezado id="t-pform" titulo={nombrePagina} migas={<><Link to="/productos">Productos</Link> / {editando ? producto.nombre : nombrePagina}</>} />
      <AvisoError error={error} titulo="No se guardó el producto" camposMostrados={CAMPOS} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo id="p-nombre" etiqueta="Nombre del producto" requerido error={campos.nombre}>
          {(p) => <input {...p} type="text" maxLength={150} value={valores.nombre} onChange={(e) => poner('nombre')(e.target.value)} />}
        </Campo>
        <Campo
          id="p-cat"
          etiqueta="Categoría"
          requerido
          error={campos.categoria_id}
          ayuda={<>¿No está la que buscas? <Link to="/categorias">Administrar categorías</Link></>}
        >
          {(p) => (
            <select {...p} value={valores.categoria_id} onChange={(e) => poner('categoria_id')(e.target.value)}>
              <option value="">Elige una categoría</option>
              {cats.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          )}
        </Campo>
        <Campo id="p-desc" etiqueta="Descripción (opcional)" error={campos.descripcion}>
          {(p) => <textarea {...p} maxLength={2000} value={valores.descripcion} onChange={(e) => poner('descripcion')(e.target.value)} />}
        </Campo>
        <div className="rejilla-2">
          <CampoDinero id="p-costo" etiqueta="Costo de compra" ayuda="Costo por unidad. Si pagaste B/. 264.00 por 12, escribe 22.00." requerido valor={valores.precio_costo} alCambiar={poner('precio_costo')} error={campos.precio_costo} />
          <CampoDinero id="p-venta" etiqueta="Precio de venta" requerido valor={valores.precio_venta} alCambiar={poner('precio_venta')} error={campos.precio_venta} />
        </div>
        <p className="ayuda">Cambiar los precios afecta solo las ventas futuras.</p>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Guardar producto'}
          </button>
          <Link className="btn btn-sec" to={editando ? `/productos/${producto.id}` : '/productos'}>
            Cancelar
          </Link>
        </div>
      </form>
    </section>
  )
}

export default function ProductoFormulario() {
  const { id } = useParams()
  useTitulo(id ? 'Editar producto' : 'Nuevo producto')
  const cats = useCargar(() => categorias.listar(), 'categorias')
  const producto = useCargar(() => (id ? productos.obtener(id) : Promise.resolve(null)), id ?? 'nuevo')
  const error = cats.error ?? producto.error
  if (error) return <ErrorCarga error={error} alReintentar={() => { cats.recargar(); producto.recargar() }} />
  if (cats.cargando || producto.cargando) return <Cargando texto="Cargando el formulario…" filas={3} columnas={2} />
  return <Formulario key={id ?? 'nuevo'} producto={producto.datos} cats={cats.datos} />
}
