// Borrador de la pantalla "Nueva compra": si la sesión vence al guardar, lo escrito no se pierde.
// Vive en sessionStorage (solo esta pestaña), ligado al id del usuario: otra persona nunca lo ve.
// Se borra al guardar, al cancelar y al cerrar sesión a mano.
const PREFIJO = 'percha.borrador.compra.'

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

// Borra todos los borradores, o todos menos los de un usuario.
export function borrarBorradores(exceptoUsuario) {
  try {
    for (const clave of Object.keys(sessionStorage)) {
      if (clave.startsWith(PREFIJO) && clave !== PREFIJO + exceptoUsuario) sessionStorage.removeItem(clave)
    }
  } catch {
    // nada que borrar
  }
}
