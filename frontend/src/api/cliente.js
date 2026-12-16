// Cliente único de la API. Todas las pantallas llaman a la API por aquí.
// Agrega el token, interpreta {error: {codigo, mensaje, detalle}} y avisa a la sesión si el token venció.

export class ErrorApi extends Error {
  constructor({ estado, codigo, mensaje, detalle = null }) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.mensaje = mensaje
    this.estado = estado // número HTTP; 0 si no hubo respuesta
    this.codigo = codigo
    this.detalle = detalle
  }

  get esRed() {
    return this.codigo === 'SIN_CONEXION'
  }

  // Errores de validación (422) por campo: { precio_venta: 'No puede ser menor...' }.
  get campos() {
    const resultado = {}
    if (this.estado !== 422 || !Array.isArray(this.detalle)) return resultado
    for (const { campo, problema } of this.detalle) {
      if (campo && problema && !(campo in resultado)) resultado[campo] = problema
    }
    return resultado
  }
}

// Códigos 401 que significan "la sesión ya no sirve" (CREDENCIALES_INVALIDAS no: es un error de login).
const CODIGOS_SESION_VENCIDA = ['TOKEN_VENCIDO', 'TOKEN_INVALIDO', 'NO_AUTENTICADO']

let enlace = { obtenerToken: () => null, alVencerSesion: () => {} }

// La sesión registra aquí cómo leer el token y qué hacer si vence.
export function configurarCliente(nuevo) {
  enlace = { ...enlace, ...nuevo }
}

function armarUrl(ruta, parametros) {
  const consulta = new URLSearchParams()
  for (const [clave, valor] of Object.entries(parametros ?? {})) {
    if (valor !== undefined && valor !== null && valor !== '') consulta.set(clave, String(valor))
  }
  const texto = consulta.toString()
  return texto ? `/api${ruta}?${texto}` : `/api${ruta}`
}

async function leerJson(respuesta) {
  try {
    return await respuesta.json()
  } catch {
    return null
  }
}

export async function solicitar(metodo, ruta, { cuerpo, parametros, signal } = {}) {
  const encabezados = { Accept: 'application/json' }
  const token = enlace.obtenerToken()
  if (token) encabezados.Authorization = `Bearer ${token}`
  if (cuerpo !== undefined) encabezados['Content-Type'] = 'application/json'

  let respuesta
  try {
    respuesta = await fetch(armarUrl(ruta, parametros), {
      method: metodo,
      headers: encabezados,
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new ErrorApi({
      estado: 0,
      codigo: 'SIN_CONEXION',
      mensaje: 'No se pudo conectar con el servidor. Revisa que esté encendido y que la conexión funcione.',
    })
  }

  const datos = await leerJson(respuesta)
  if (respuesta.ok) return datos

  const info = datos?.error
  const error = new ErrorApi({
    estado: respuesta.status,
    codigo: info?.codigo ?? (respuesta.status >= 500 ? 'ERROR_INTERNO' : 'ERROR_HTTP'),
    mensaje:
      info?.mensaje ??
      (respuesta.status >= 500
        ? 'El servidor tuvo un problema. Intenta de nuevo en un momento.'
        : 'No se pudo atender la solicitud.'),
    detalle: info?.detalle ?? null,
  })
  // Se avisa con el token que usó esta solicitud: si ya hay otra sesión, un 401 tardío no la cierra.
  const sesionInvalida =
    (respuesta.status === 401 && CODIGOS_SESION_VENCIDA.includes(error.codigo)) ||
    (respuesta.status === 403 && error.codigo === 'USUARIO_INACTIVO' && token)
  if (sesionInvalida) enlace.alVencerSesion(error, token)
  throw error
}

export const api = {
  get: (ruta, opciones) => solicitar('GET', ruta, opciones),
  post: (ruta, cuerpo, opciones) => solicitar('POST', ruta, { ...opciones, cuerpo }),
  patch: (ruta, cuerpo, opciones) => solicitar('PATCH', ruta, { ...opciones, cuerpo }),
  borrar: (ruta, opciones) => solicitar('DELETE', ruta, opciones),
}

// Consulta /api/salud (no usa el formato de error). Devuelve 'ok' o 'degradado'; lanza si la API no responde.
export async function consultarSalud(signal) {
  const respuesta = await fetch('/api/salud', { signal })
  if (respuesta.ok || respuesta.status === 503) {
    const datos = await respuesta.json()
    if (datos.estado === 'ok' || datos.estado === 'degradado') return datos.estado
  }
  throw new Error(`Respuesta inesperada de la API (${respuesta.status})`)
}
