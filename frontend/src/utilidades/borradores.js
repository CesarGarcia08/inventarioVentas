// Borradores de "Nueva compra" y "Nueva venta": si la sesión vence al guardar, lo escrito no se pierde.
// Vive en sessionStorage (solo esta pestaña), ligado al id del usuario: otra persona nunca lo ve.
// Se borra al guardar, al cancelar y al cerrar sesión a mano.
const BASE = 'percha.borrador.'
const PREFIJO = `${BASE}compra.`
const PREFIJO_VENTA = `${BASE}venta.`
const PREFIJO_DEVOLUCION = `${BASE}devolucion.`

export function leerBorradorCompra(idUsuario) {
  try {
    const datos = JSON.parse(sessionStorage.getItem(PREFIJO + idUsuario) ?? 'null')
    if (datos && typeof datos.encabezado === 'object' && Array.isArray(datos.filas)) return datos
  } catch {
    // un borrador dañado se ignora
  }
  return null
}

const vacio = ({ encabezado, filas }) =>
  !encabezado.proveedor_id &&
  !encabezado.numero_documento &&
  !encabezado.notas &&
  filas.every((f) => !f.variante_id && !f.costo_unitario && (f.cantidad === '1' || f.cantidad === ''))

export function guardarBorradorCompra(idUsuario, datos) {
  try {
    if (vacio(datos)) sessionStorage.removeItem(PREFIJO + idUsuario)
    else sessionStorage.setItem(PREFIJO + idUsuario, JSON.stringify(datos))
  } catch {
    // sin sessionStorage no hay borrador, y no pasa nada más
  }
}

export function borrarBorradorCompra(idUsuario) {
  try {
    sessionStorage.removeItem(PREFIJO + idUsuario)
  } catch {
    // nada que borrar
  }
}

// Carrito de la venta en curso: solo lo escrito (variante, cantidad y el nombre para mostrarlo); los precios y totales
// siempre se vuelven a pedir al backend. `pendiente` es true entre enviar la venta y recibir una respuesta definitiva
// (2xx o 4xx): si la página se recarga en ese intervalo, hay que verificar la lista de ventas antes de volver a confirmar.
export const MAX_LINEAS_VENTA = 200
const texto = (v, max = 200) => typeof v === 'string' && v.length <= max
const MAX_ID = 2147483647

// Un borrador dañado o manipulado se descarta entero: la pantalla nunca recibe datos con otra forma.
function validarBorradorVenta(datos) {
  if (!datos || typeof datos !== 'object' || !Array.isArray(datos.lineas)) return null
  if (datos.lineas.length === 0 || datos.lineas.length > MAX_LINEAS_VENTA) return null
  const vistos = new Set()
  const lineas = []
  for (const l of datos.lineas) {
    if (!l || typeof l !== 'object') return null
    if (!Number.isInteger(l.variante_id) || l.variante_id < 1 || l.variante_id > MAX_ID || vistos.has(l.variante_id)) return null
    vistos.add(l.variante_id)
    if (typeof l.cantidad !== 'string' || l.cantidad.length > 12) return null
    for (const campo of ['sku', 'producto', 'talla', 'color', 'categoria']) if (!texto(l[campo])) return null
    lineas.push({ variante_id: l.variante_id, cantidad: l.cantidad, sku: l.sku, producto: l.producto, talla: l.talla, color: l.color, categoria: l.categoria })
  }
  if (datos.notas !== undefined && !texto(datos.notas, 2000)) return null
  return { lineas, notas: datos.notas ?? '', pendiente: datos.pendiente === true }
}

export function leerBorradorVenta(idUsuario) {
  try {
    const crudo = sessionStorage.getItem(PREFIJO_VENTA + idUsuario)
    if (crudo === null) return null
    const valido = validarBorradorVenta(JSON.parse(crudo))
    if (!valido) sessionStorage.removeItem(PREFIJO_VENTA + idUsuario)
    return valido
  } catch {
    try {
      sessionStorage.removeItem(PREFIJO_VENTA + idUsuario)
    } catch {
      // nada que borrar
    }
    return null
  }
}

export function guardarBorradorVenta(idUsuario, datos) {
  try {
    if (datos.lineas.length === 0) sessionStorage.removeItem(PREFIJO_VENTA + idUsuario)
    else sessionStorage.setItem(PREFIJO_VENTA + idUsuario, JSON.stringify(datos))
  } catch {
    // sin sessionStorage no hay borrador, y no pasa nada más
  }
}

export function borrarBorradorVenta(idUsuario) {
  try {
    sessionStorage.removeItem(PREFIJO_VENTA + idUsuario)
  } catch {
    // nada que borrar
  }
}

// Marca "devolución pendiente de verificar", por usuario y venta (misma idea que `pendiente` en la venta).
const clavePendienteDevolucion = (idUsuario, idVenta) => `${PREFIJO_DEVOLUCION}${idUsuario}.${idVenta}`
export function devolucionPendiente(idUsuario, idVenta) {
  try {
    return sessionStorage.getItem(clavePendienteDevolucion(idUsuario, idVenta)) === '1'
  } catch {
    return false
  }
}
export function marcarDevolucionPendiente(idUsuario, idVenta, pendiente) {
  try {
    if (pendiente) sessionStorage.setItem(clavePendienteDevolucion(idUsuario, idVenta), '1')
    else sessionStorage.removeItem(clavePendienteDevolucion(idUsuario, idVenta))
  } catch {
    // sin sessionStorage no hay marca
  }
}

// Borra todos los borradores, o todos menos los de un usuario.
export function borrarBorradores(exceptoUsuario) {
  try {
    for (const clave of Object.keys(sessionStorage)) {
      if (!clave.startsWith(BASE)) continue
      if (exceptoUsuario !== undefined && (clave === PREFIJO + exceptoUsuario || clave === PREFIJO_VENTA + exceptoUsuario || clave.startsWith(`${PREFIJO_DEVOLUCION}${exceptoUsuario}.`))) continue
      sessionStorage.removeItem(clave)
    }
  } catch {
    // nada que borrar
  }
}
