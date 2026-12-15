import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { consultarSalud } from '../api/cliente.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import Perchero from '../componentes/Perchero.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const SALUD = {
  degradado: 'La API responde, pero la base de datos no está disponible. Por ahora no se podrá iniciar sesión.',
  error: 'No se pudo consultar la API. Verifica que el backend esté en ejecución.',
}

// Avisa si la API o la base de datos no responden. Si todo funciona, no muestra nada.
function EstadoDelSistema() {
  const [estado, setEstado] = useState('ok')
  const [intento, setIntento] = useState(0)
  const reintentar = useCallback(() => setIntento((n) => n + 1), [])

  useEffect(() => {
    const control = new AbortController()
    consultarSalud(control.signal)
      .then(setEstado)
      .catch((error) => {
        if (error.name !== 'AbortError') setEstado('error')
      })
    return () => control.abort()
  }, [intento])

  if (estado === 'ok') return null
  return (
    <Aviso
      tipo="error"
      titulo="El sistema no está disponible"
      acciones={
        <button className="btn btn-sec" type="button" onClick={reintentar}>
          Reintentar
        </button>
      }
    >
      {SALUD[estado]}
    </Aviso>
  )
}

// Código de barras del talón: adorno, no codifica nada.
const BARRAS = [0, 4, 9, 12, 18, 21, 24, 30, 33, 39, 42, 47, 53, 56, 60, 66, 69, 75, 78, 83, 87, 92, 95, 100]

export default function IniciarSesion() {
  useTitulo('Iniciar sesión')
  const { estado, aviso, salidaManual, iniciarSesion, descartarAviso } = useSesion()
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [verClave, setVerClave] = useState(false)
  const [locales, setLocales] = useState(null)
  const { enviando, error, enviar } = useEnvio()
  const formulario = useRef(null)
  const perchero = useRef(null)
  useEnfocarError(formulario, locales, error)

  // Si la sesión venció se vuelve a donde se estaba; si se cerró a mano, el siguiente usuario entra a Inicio.
  const [vieneDeSalidaManual] = useState(salidaManual) // se fija al abrir: iniciar sesión lo reinicia
  const destino = vieneDeSalidaManual ? '/' : (ubicacion.state?.desde ?? '/')
  if (estado === 'activa') return <Navigate to={destino} replace />

  async function alEnviar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!email.trim()) faltan.email = 'Escribe tu correo electrónico.'
    if (!password) faltan.password = 'Escribe tu contraseña.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    descartarAviso()
    perchero.current?.impulsar()
    const usuario = await enviar(() => iniciarSesion(email.trim(), password))
    if (usuario) navegar(destino, { replace: true })
  }

  const campos = { ...camposDeError(error), ...locales }
  return (
    <Perchero ref={perchero}>
      <main className={`colgante${error ? ' rechazo' : ''}`} aria-busy={enviando}>
        <div className="respaldo" aria-hidden="true" />
        <svg className="cordon" viewBox="0 0 80 88" aria-hidden="true">
          <path d="M40 74C18 52 24 18 37 2M40 74C60 52 56 18 43 2" fill="none" stroke="#f3ead6" strokeWidth="3.2" strokeLinecap="round" />
          <circle cx="40" cy="74" r="11" fill="#22345f" stroke="#fff3cf" strokeWidth="5" />
          <path d="M40 74C30 66 27 56 26 46M40 74C50 66 53 56 54 46" fill="none" stroke="#f3ead6" strokeWidth="3.2" strokeLinecap="round" />
        </svg>
        <div className="etiqueta">
          <header className="cinta">
            <h1>Iniciar sesión</h1>
            <p>Entra con tu correo de la tienda.</p>
          </header>
          <form onSubmit={alEnviar} noValidate ref={formulario}>
            <EstadoDelSistema />
            {aviso && (
              <Aviso tipo="info" titulo="Tu sesión se cerró">
                {aviso}
              </Aviso>
            )}
            <AvisoError error={error} titulo="No se pudo iniciar sesión" camposMostrados={['email', 'password']} />
            <Campo id="l-correo" etiqueta="Correo electrónico" error={campos.email}>
              {(p) => (
                <div className="caja">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="3" y="5" width="18" height="14" rx="2" />
                    <path d="m4 7 8 6 8-6" />
                  </svg>
                  <input {...p} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
                </div>
              )}
            </Campo>
            <Campo id="l-clave" etiqueta="Contraseña" error={campos.password}>
              {(p) => (
                <div className="caja">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="5" y="10" width="14" height="10" rx="2" />
                    <path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v2" />
                  </svg>
                  <input {...p} type={verClave ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
                  <button type="button" className="ver" onClick={() => setVerClave((v) => !v)}>
                    {verClave ? 'Ocultar' : 'Ver'}
                    {' '}
                    <span className="solo-lector">la contraseña</span>
                  </button>
                </div>
              )}
            </Campo>
            <button className="entra" type="submit" disabled={enviando}>
              {enviando ? 'Entrando…' : 'Iniciar sesión'}
              {!enviando && (
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M4 12h15M13 6l6 6-6 6" />
                </svg>
              )}
            </button>
          </form>
          <div className="talon">
            <span>¿No puedes entrar? Avísale al administrador de la tienda.</span>
            <svg viewBox="0 0 104 44" aria-hidden="true">
              {BARRAS.map((x, i) => (
                <path key={x} d={`M${x + 1} 0V44`} stroke="currentColor" strokeWidth={[2, 1, 3, 1.5][(i * 7) % 4]} />
              ))}
            </svg>
          </div>
        </div>
      </main>
    </Perchero>
  )
}
