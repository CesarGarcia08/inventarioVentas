import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { categorias } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

function FilaCategoria({ categoria, alCambiar }) {
  const [editando, setEditando] = useState(false)
  const [nombre, setNombre] = useState(categoria.nombre)
  const { enviando, error, enviar, limpiar } = useEnvio()
  const [local, setLocal] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, local, error)

  async function guardar(evento) {
    evento.preventDefault()
    if (!nombre.trim()) {
      setLocal({ texto: `Escribe el nuevo nombre de ${categoria.nombre}.` })
      return
    }
    setLocal(null)
    const hecho = await enviar(() => categorias.renombrar(categoria.id, nombre.trim()))
    if (hecho) {
      setEditando(false)
      alCambiar(`Categoría renombrada a «${hecho.nombre}».`)
    }
  }
  function cancelar() {
    setEditando(false)
    setNombre(categoria.nombre)
    setLocal(null)
    limpiar()
  }
  const campos = { ...camposDeError(error, { NOMBRE_DUPLICADO: 'nombre' }), ...(local ? { nombre: local.texto } : {}) }

  return (
    <tr>
      <th scope="row">{categoria.nombre}</th>
      <td className="libre">
        {editando ? (
          <form onSubmit={guardar} noValidate ref={formulario}>
            <Campo id={`c-${categoria.id}`} etiqueta={`Nuevo nombre de ${categoria.nombre}`} error={campos.nombre}>
              {(p) => (
                <div className="campo-fila">
                  <input {...p} type="text" maxLength={80} value={nombre} onChange={(e) => setNombre(e.target.value)} />
                  <button className="btn btn-chico" type="submit" disabled={enviando}>
                    Guardar
                  </button>
                  <button className="btn btn-sec btn-chico" type="button" onClick={cancelar}>
                    Cancelar
                  </button>
                </div>
              )}
            </Campo>
            {error && !campos.nombre && <AvisoError error={error} />}
          </form>
        ) : (
          <button className="btn btn-sec btn-chico" type="button" onClick={() => setEditando(true)} aria-label={`Renombrar ${categoria.nombre}`}>
            Renombrar
          </button>
        )}
      </td>
    </tr>
  )
}

export default function Categorias() {
  useTitulo('Categorías')
  const lista = useCargar(() => categorias.listar(), 'categorias')
  const [nombre, setNombre] = useState('')
  const [local, setLocal] = useState(null)
  const [ok, setOk] = useState(null)
  const { enviando, error, enviar } = useEnvio()
  const formulario = useRef(null)
  useEnfocarError(formulario, local, error)

  async function agregar(evento) {
    evento.preventDefault()
    setOk(null)
    if (!nombre.trim()) {
      setLocal({ texto: 'Escribe el nombre de la categoría.' })
      return
    }
    setLocal(null)
    const creada = await enviar(() => categorias.crear(nombre.trim()))
    if (creada) {
      setNombre('')
      setOk(`Categoría «${creada.nombre}» agregada.`)
      lista.recargar()
    }
  }

  const campos = camposDeError(error, { NOMBRE_DUPLICADO: 'nombre' })
  const errorNombre = local?.texto ?? campos.nombre

  return (
    <section className="pantalla" aria-labelledby="t-cat">
      <Encabezado id="t-cat" titulo="Categorías" migas={<><Link to="/productos">Productos</Link> / Categorías</>} />
      {ok && <Aviso tipo="ok">{ok}</Aviso>}
      <AvisoError error={error} titulo="No se agregó la categoría" camposMostrados={['nombre']} />
      <form className="tarjeta" onSubmit={agregar} noValidate ref={formulario} style={{ maxWidth: '42rem' }}>
        <Campo id="c-nombre" etiqueta="Nombre de la nueva categoría" error={errorNombre}>
          {(p) => (
            <div className="campo-fila">
              <input {...p} type="text" maxLength={80} value={nombre} onChange={(e) => setNombre(e.target.value)} />
              <button className="btn" type="submit" disabled={enviando}>
                {enviando ? 'Agregando…' : 'Agregar categoría'}
              </button>
            </div>
          )}
        </Campo>
      </form>
      {lista.cargando && <Cargando texto="Cargando categorías…" columnas={2} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.length === 0 && (
        <EstadoVacio titulo="Todavía no hay categorías" texto="Agrega la primera con el formulario de arriba." />
      )}
      {lista.datos && lista.datos.length > 0 && (
        <Tabla etiqueta="Lista de categorías" estilo={{ maxWidth: '42rem' }}>
            <caption>
              {lista.datos.length} {lista.datos.length === 1 ? 'categoría' : 'categorías'}{' '}
              <span className="ayuda">Se pueden renombrar, no borrar</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.map((c) => (
                <FilaCategoria key={`${c.id}-${c.nombre}`} categoria={c} alCambiar={(mensaje) => { setOk(mensaje); lista.recargar() }} />
              ))}
            </tbody>
          </Tabla>
      )}
    </section>
  )
}
