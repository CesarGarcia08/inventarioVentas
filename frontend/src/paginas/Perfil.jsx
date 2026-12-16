import { useRef, useState } from 'react'
import { autenticacion } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'
import { LARGO_MINIMO_CLAVE, revisarClave, revisarNombreYCorreo } from '../utilidades/usuarios.js'

export default function Perfil() {
  useTitulo('Mi perfil')
  const { usuario, actualizarUsuario } = useSesion()
  const { enviando, error, enviar } = useEnvio()
  const [valores, setValores] = useState({ nombre: usuario.nombre, email: usuario.email, clave: '', repetida: '', actual: '' })
  const [locales, setLocales] = useState(null)
  const [guardado, setGuardado] = useState(false)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => {
    setGuardado(false)
    setValores((v) => ({ ...v, [campo]: e.target.value }))
  }

  const cambiaCorreo = valores.email.trim().toLowerCase() !== usuario.email.toLowerCase()
  const cambiaClave = Boolean(valores.clave || valores.repetida)
  const pideActual = cambiaCorreo || cambiaClave

  async function guardar(evento) {
    evento.preventDefault()
    setGuardado(false)
    const faltan = { ...revisarNombreYCorreo(valores), ...(cambiaClave ? revisarClave(valores.clave, valores.repetida) : {}) }
    if (pideActual && !valores.actual) faltan.actual = 'Escribe tu contraseña actual.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = { nombre: valores.nombre.trim() }
    if (cambiaCorreo) cuerpo.email = valores.email.trim()
    if (cambiaClave) cuerpo.password_nueva = valores.clave
    if (pideActual) cuerpo.password_actual = valores.actual
    const nuevo = await enviar(() => autenticacion.cambiarPerfil(cuerpo))
    if (nuevo) {
      actualizarUsuario(nuevo)
      setValores({ nombre: nuevo.nombre, email: nuevo.email, clave: '', repetida: '', actual: '' })
      setGuardado(true)
    }
  }

  const campos = { ...camposDeError(error, { EMAIL_DUPLICADO: 'email' }), ...locales }
  return (
    <section className="pantalla" aria-labelledby="t-perfil">
      <Encabezado id="t-perfil" titulo="Mi perfil" />
      {guardado && <Aviso tipo="ok">Cambios guardados.</Aviso>}
      <AvisoError error={error} titulo="No se guardó tu perfil" camposMostrados={['nombre', 'email', 'password_nueva', 'password_actual']} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo id="pf-nombre" etiqueta="Nombre" requerido error={campos.nombre} ayuda="Se ve en el menú y en las operaciones que registraste.">
          {(p) => <input {...p} type="text" autoComplete="name" maxLength={100} value={valores.nombre} onChange={poner('nombre')} />}
        </Campo>
        <Campo id="pf-email" etiqueta="Correo" requerido error={campos.email} ayuda="Con este correo inicias sesión.">
          {(p) => <input {...p} type="email" autoComplete="email" maxLength={255} value={valores.email} onChange={poner('email')} />}
        </Campo>
        <div className="rejilla-2">
          <Campo id="pf-clave" etiqueta="Contraseña nueva (opcional)" error={campos.clave ?? campos.password_nueva} ayuda={`Al menos ${LARGO_MINIMO_CLAVE} caracteres. Vacía, no cambia.`}>
            {(p) => <input {...p} type="password" autoComplete="new-password" maxLength={256} value={valores.clave} onChange={poner('clave')} />}
          </Campo>
          <Campo id="pf-repetida" etiqueta="Repite la contraseña nueva" error={campos.repetida}>
            {(p) => <input {...p} type="password" autoComplete="new-password" maxLength={256} value={valores.repetida} onChange={poner('repetida')} />}
          </Campo>
        </div>
        {pideActual && (
          <Campo id="pf-actual" etiqueta="Contraseña actual" requerido error={campos.actual ?? campos.password_actual} ayuda="Hace falta para cambiar el correo o la contraseña.">
            {(p) => <input {...p} type="password" autoComplete="current-password" maxLength={256} value={valores.actual} onChange={poner('actual')} />}
          </Campo>
        )}
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : 'Guardar cambios'}
          </button>
        </div>
      </form>
    </section>
  )
}
