import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { configurarCliente } from '../api/cliente.js'
import { autenticacion } from '../api/servicios.js'
import { borrarBorradores } from '../utilidades/borradores.js'

const CLAVE = 'percha.token'
const SesionContext = createContext(null)

export function useSesion() {
  const contexto = useContext(SesionContext)
  if (!contexto) throw new Error('useSesion se usa dentro de <ProveedorSesion>')
  return contexto
}

function leerToken() {
  try {
    return sessionStorage.getItem(CLAVE)
  } catch {
    return null
  }
}

function guardarToken(token) {
  try {
    if (token) sessionStorage.setItem(CLAVE, token)
    else sessionStorage.removeItem(CLAVE)
  } catch {
    // Sin sessionStorage la sesión dura solo mientras la pestaña no se recargue.
  }
}

// estado: 'verificando' (hay token guardado y se valida con /api/auth/yo), 'anonima' o 'activa'.
export function ProveedorSesion({ children }) {
  const [tokenInicial] = useState(leerToken)
  const token = useRef(tokenInicial)
  const [usuario, setUsuario] = useState(null)
  const [estado, setEstado] = useState(tokenInicial ? 'verificando' : 'anonima')
  const [aviso, setAviso] = useState(null)
  const [salidaManual, setSalidaManual] = useState(false)

  const cerrar = useCallback((mensaje = null, manual = false) => {
    setSalidaManual(manual)
    if (manual) borrarBorradores() // al salir a mano no queda nada escrito para la siguiente persona
    token.current = null
    guardarToken(null)
    setUsuario(null)
    setEstado('anonima')
    setAviso(mensaje)
  }, [])

  useEffect(() => {
    configurarCliente({
      obtenerToken: () => token.current,
      alVencerSesion: (error, tokenUsado) => {
        if (tokenUsado !== token.current) return // respuesta tardía de una sesión anterior
        cerrar(
          error.codigo === 'USUARIO_INACTIVO'
            ? 'Tu usuario fue desactivado. Habla con el administrador.'
            : 'Tu sesión venció o ya no es válida. Inicia sesión de nuevo para continuar.',
        )
      },
    })
  }, [cerrar])

  // Al recargar la página, el token guardado se valida con el backend.
  useEffect(() => {
    if (!token.current) return undefined
    const control = new AbortController()
    autenticacion
      .quienSoy({ signal: control.signal })
      .then((datos) => {
        setUsuario(datos)
        setEstado('activa')
      })
      .catch((error) => {
        if (error.name === 'AbortError') return
        // Un 401 ya cerró la sesión desde el cliente; cualquier otro fallo también la deja cerrada.
        if (error.estado !== 401 && error.codigo !== 'USUARIO_INACTIVO') {
          cerrar(
            error.esRed
              ? 'No se pudo comprobar tu sesión porque el servidor no responde. Intenta iniciar sesión de nuevo.'
              : error.mensaje,
          )
        }
      })
    return () => control.abort()
  }, [cerrar])

  const iniciarSesion = useCallback(async (email, password) => {
    const datos = await autenticacion.iniciarSesion(email, password)
    borrarBorradores(datos.usuario.id) // los borradores de otra persona no se ven ni se conservan
    token.current = datos.access_token
    guardarToken(datos.access_token)
    setUsuario(datos.usuario)
    setAviso(null)
    setSalidaManual(false)
    setEstado('activa')
    return datos.usuario
  }, [])

  const valor = useMemo(
    () => ({
      usuario,
      estado,
      aviso,
      salidaManual,
      esAdministrador: usuario?.rol === 'administrador',
      iniciarSesion,
      actualizarUsuario: setUsuario, // tras editar el perfil, el menú muestra el nombre nuevo
      cerrarSesion: () => cerrar(null, true),
      descartarAviso: () => setAviso(null),
    }),
    [usuario, estado, aviso, salidaManual, iniciarSesion, cerrar],
  )
  return <SesionContext.Provider value={valor}>{children}</SesionContext.Provider>
}
