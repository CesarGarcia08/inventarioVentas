import { useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ErrorApi } from '../api/cliente.js'
import { proveedores } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { cargarTodas, useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const CAMPOS = ['nombre', 'contacto', 'telefono', 'email', 'activo']

function Formulario({ proveedor }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const editando = Boolean(proveedor)
  const [valores, setValores] = useState({
    nombre: proveedor?.nombre ?? '',
    contacto: proveedor?.contacto ?? '',
    telefono: proveedor?.telefono ?? '',
    email: proveedor?.email ?? '',
    activo: proveedor ? String(proveedor.activo) : 'true',
  })
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => setValores((v) => ({ ...v, [campo]: e.target.value }))

  async function guardar(evento) {
    evento.preventDefault()
    if (!valores.nombre.trim()) {
      setLocales({ nombre: 'Escribe el nombre del proveedor.' })
      return
    }
    setLocales({})
    const cuerpo = {
      nombre: valores.nombre.trim(),
      contacto: valores.contacto.trim() || null,
      telefono: valores.telefono.trim() || null,
      email: valores.email.trim() || null,
    }
    if (editando) cuerpo.activo = valores.activo === 'true'
    const guardado = await enviar(() => (editando ? proveedores.cambiar(proveedor.id, cuerpo) : proveedores.crear(cuerpo)))
    if (guardado) navegar('/proveedores', { state: { aviso: editando ? 'Cambios guardados.' : 'Proveedor guardado.' } })
  }

  const campos = { ...camposDeError(error), ...locales }
  return (
    <section className="pantalla" aria-labelledby="t-pvform">
      <Encabezado id="t-pvform" titulo={editando ? 'Editar proveedor' : 'Nuevo proveedor'} migas={<><Link to="/proveedores">Proveedores</Link> / {editando ? proveedor.nombre : 'Nuevo proveedor'}</>} />
      <AvisoError error={error} titulo="No se guardó el proveedor" camposMostrados={CAMPOS} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo id="pv-nombre" etiqueta="Nombre del proveedor" requerido error={campos.nombre}>
          {(p) => <input {...p} type="text" maxLength={150} value={valores.nombre} onChange={poner('nombre')} />}
        </Campo>
        <Campo id="pv-contacto" etiqueta="Persona de contacto (opcional)" error={campos.contacto}>
          {(p) => <input {...p} type="text" maxLength={100} value={valores.contacto} onChange={poner('contacto')} />}
        </Campo>
        <div className="rejilla-2">
          <Campo id="pv-tel" etiqueta="Teléfono (opcional)" error={campos.telefono}>
            {(p) => <input {...p} type="tel" maxLength={30} value={valores.telefono} onChange={poner('telefono')} />}
          </Campo>
          <Campo id="pv-mail" etiqueta="Correo (opcional)" error={campos.email}>
            {(p) => <input {...p} type="email" maxLength={255} value={valores.email} onChange={poner('email')} />}
          </Campo>
        </div>
        {editando && (
          <Campo id="pv-activo" etiqueta="Estado" error={campos.activo} ayuda="Un proveedor inactivo conserva su historial de compras.">
            {(p) => (
              <select {...p} style={{ maxWidth: '14rem' }} value={valores.activo} onChange={poner('activo')}>
                <option value="true">Activo</option>
                <option value="false">Inactivo</option>
              </select>
            )}
          </Campo>
        )}
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Guardar proveedor'}
          </button>
          <Link className="btn btn-sec" to="/proveedores">
            Cancelar
          </Link>
        </div>
      </form>
    </section>
  )
}

export default function ProveedorFormulario() {
  const { id } = useParams()
  useTitulo(id ? 'Editar proveedor' : 'Nuevo proveedor')
  const ubicacion = useLocation()
  const pasado = ubicacion.state?.proveedor
  // La API no tiene GET /api/proveedores/{id}: se usa el que viene de la lista o se busca en el listado.
  const cargado = useCargar(async () => {
    if (!id) return null
    if (pasado && String(pasado.id) === id) return pasado
    const { items: todos } = await cargarTodas(proveedores.listar)
    const encontrado = todos.find((p) => String(p.id) === id)
    if (!encontrado) {
      throw new ErrorApi({ estado: 404, codigo: 'NO_ENCONTRADO', mensaje: 'El proveedor no existe.', detalle: { recurso: 'proveedor', id: Number(id) } })
    }
    return encontrado
  }, id ?? 'nuevo')

  if (cargado.cargando) return <Cargando texto="Cargando el proveedor…" filas={3} columnas={2} />
  if (cargado.error) return <ErrorCarga error={cargado.error} alReintentar={cargado.recargar} />
  return <Formulario key={id ?? 'nuevo'} proveedor={cargado.datos} />
}
