import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { vendedores } from '../api/servicios.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'
import { LARGO_MINIMO_CLAVE, revisarClave, revisarNombreYCorreo } from '../utilidades/usuarios.js'

// Eliminar pide una segunda confirmación en la misma pantalla.
function Eliminar({ vendedor }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const [confirmando, setConfirmando] = useState(false)
  const boton = useRef(null)
  const cancelado = useRef(false)
  // Al arrepentirse, el foco vuelve al botón «Eliminar».
  useEffect(() => {
    if (!confirmando && cancelado.current) boton.current?.focus()
    cancelado.current = false
  }, [confirmando])

  async function eliminar() {
    const respuesta = await enviar(() => vendedores.eliminar(vendedor.id))
    if (respuesta !== undefined) navegar('/vendedores', { state: { aviso: `Se eliminó a ${vendedor.nombre}.` } })
    else setConfirmando(false)
  }

  return (
    <section className="formulario tarjeta" aria-labelledby="t-eliminar">
      <h2 id="t-eliminar">Eliminar vendedor</h2>
      <p className="ayuda">Solo se puede si nunca registró una operación. Si ya tiene ventas, desactívalo: su historial se conserva.</p>
      <AvisoError error={error} titulo="No se eliminó" />
      <div className="botones">
        {confirmando ? (
          <>
            <button className="btn btn-peligro" type="button" autoFocus disabled={enviando} onClick={eliminar}>
              {enviando ? 'Eliminando…' : `Sí, eliminar a ${vendedor.nombre}`}
            </button>
            <button className="btn btn-sec" type="button" onClick={() => { cancelado.current = true; setConfirmando(false) }}>
              No eliminar
            </button>
          </>
        ) : (
          <button className="btn btn-peligro" type="button" ref={boton} onClick={() => setConfirmando(true)}>
            Eliminar
          </button>
        )}
      </div>
    </section>
  )
}

function Formulario({ vendedor }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const editando = Boolean(vendedor)
  const [valores, setValores] = useState({ nombre: vendedor?.nombre ?? '', email: vendedor?.email ?? '', activo: String(vendedor?.activo ?? true), clave: '', repetida: '' })
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => setValores((v) => ({ ...v, [campo]: e.target.value }))

  async function guardar(evento) {
    evento.preventDefault()
    const cambiaClave = !editando || valores.clave || valores.repetida
    const faltan = { ...revisarNombreYCorreo(valores), ...(cambiaClave ? revisarClave(valores.clave, valores.repetida) : {}) }
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = { nombre: valores.nombre.trim(), email: valores.email.trim() }
    if (editando) cuerpo.activo = valores.activo === 'true'
    if (cambiaClave) cuerpo.password = valores.clave
    const guardado = await enviar(() => (editando ? vendedores.cambiar(vendedor.id, cuerpo) : vendedores.crear(cuerpo)))
    if (guardado) navegar('/vendedores', { state: { aviso: editando ? `Cambios de ${guardado.nombre} guardados.` : `${guardado.nombre} ya puede entrar con su correo y contraseña.` } })
  }

  const campos = { ...camposDeError(error, { EMAIL_DUPLICADO: 'email' }), ...locales }
  return (
    <section className="pantalla" aria-labelledby="t-vdform">
      <Encabezado id="t-vdform" titulo={editando ? 'Editar vendedor' : 'Nuevo vendedor'} migas={<><Link to="/vendedores">Vendedores</Link> / {editando ? vendedor.nombre : 'Nuevo vendedor'}</>} />
      <AvisoError error={error} titulo="No se guardó el vendedor" camposMostrados={['nombre', 'email', 'password', 'activo']} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo id="vd-nombre" etiqueta="Nombre" requerido error={campos.nombre}>
          {(p) => <input {...p} type="text" autoComplete="off" maxLength={100} value={valores.nombre} onChange={poner('nombre')} />}
        </Campo>
        <Campo id="vd-email" etiqueta="Correo" requerido error={campos.email} ayuda="Con este correo inicia sesión.">
          {(p) => <input {...p} type="email" autoComplete="off" maxLength={255} value={valores.email} onChange={poner('email')} />}
        </Campo>
        {editando && (
          <Campo id="vd-activo" etiqueta="Estado" error={campos.activo} ayuda="Un vendedor inactivo no puede entrar, pero conserva su historial.">
            {(p) => (
              <select {...p} style={{ maxWidth: '14rem' }} value={valores.activo} onChange={poner('activo')}>
                <option value="true">Activo</option>
                <option value="false">Inactivo</option>
              </select>
            )}
          </Campo>
        )}
        <div className="rejilla-2">
          <Campo id="vd-clave" etiqueta={editando ? 'Contraseña nueva (opcional)' : 'Contraseña'} requerido={!editando} error={campos.clave ?? campos.password} ayuda={editando ? 'Déjala vacía para no cambiarla.' : `Al menos ${LARGO_MINIMO_CLAVE} caracteres.`}>
            {(p) => <input {...p} type="password" autoComplete="new-password" maxLength={256} value={valores.clave} onChange={poner('clave')} />}
          </Campo>
          <Campo id="vd-repetida" etiqueta="Repite la contraseña" requerido={!editando} error={campos.repetida}>
            {(p) => <input {...p} type="password" autoComplete="new-password" maxLength={256} value={valores.repetida} onChange={poner('repetida')} />}
          </Campo>
        </div>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Crear vendedor'}
          </button>
          <Link className="btn btn-sec" to="/vendedores">
            Cancelar
          </Link>
        </div>
      </form>
      {editando && <Eliminar vendedor={vendedor} />}
    </section>
  )
}

export default function VendedorFormulario() {
  const { id } = useParams()
  useTitulo(id ? 'Editar vendedor' : 'Nuevo vendedor')
  const cargado = useCargar(async () => (id ? vendedores.obtener(id) : null), id ?? 'nuevo')
  if (cargado.cargando) return <Cargando texto="Cargando el vendedor…" filas={3} columnas={2} />
  if (cargado.error) return <ErrorCarga error={cargado.error} alReintentar={cargado.recargar} />
  return <Formulario key={id ?? 'nuevo'} vendedor={cargado.datos} />
}
