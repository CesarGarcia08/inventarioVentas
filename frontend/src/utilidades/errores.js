import { ErrorApi } from '../api/cliente.js'

// Errores de campo para un formulario: los 422 por campo y, si se indica, algunos códigos 409
// que pertenecen a un campo (por ejemplo SKU_DUPLICADO -> sku).
export function camposDeError(error, porCodigo = {}) {
  if (!error) return {}
  const campos = { ...error.campos }
  const campo = porCodigo[error.codigo]
  if (campo) campos[campo] = error.mensaje
  return campos
}

export function comoErrorApi(error) {
  if (error instanceof ErrorApi) return error
  console.error('Error inesperado:', error)
  return new ErrorApi({ estado: 0, codigo: 'ERROR_INESPERADO', mensaje: 'Ocurrió un error inesperado en la pantalla.' })
}

// Convierte un texto de un campo numérico en entero, o devuelve null si no lo es.
export function aEntero(texto) {
  const limpio = String(texto ?? '').trim()
  return /^\d{1,10}$/.test(limpio) ? Number(limpio) : null
}

const RECURSOS = {
  producto: ['El producto', '/productos', 'Ir a productos'],
  variante: ['La variante', '/productos', 'Ir a productos'],
  categoria: ['La categoría', '/categorias', 'Ir a categorías'],
  proveedor: ['El proveedor', '/proveedores', 'Ir a proveedores'],
  vendedor: ['El vendedor', '/vendedores', 'Ir a vendedores'],
  compra: ['La compra', '/compras', 'Ir a compras'],
  venta: ['La venta', '/ventas', 'Ir a ventas'],
  devolucion: ['La devolución', '/devoluciones', 'Ir a devoluciones'],
  promocion: ['La promoción', '/promociones', 'Ir a promociones'],
}

// Un 404 con `detalle.recurso` se explica con palabras de la tienda y lleva a la lista correspondiente.
export function describir404(error) {
  const recurso = RECURSOS[error?.detalle?.recurso]
  if (error?.estado !== 404 || !recurso) return null
  const [nombre, ruta, enlace] = recurso
  const numero = error.detalle.id ? ` n.º ${error.detalle.id}` : ''
  return { mensaje: `${nombre}${numero} no existe o ya no está disponible.`, ruta, enlace }
}

// Resultado incierto de un envío: no hubo respuesta (estado 0) o el servidor falló (>= 500). La operación pudo haberse guardado.
export const esIncierto = (error) => error.estado === 0 || error.estado >= 500

// Errores de negocio (el servidor entendió y rechazó la solicitud): no son un fallo para reintentar.
export const esDeNegocio = (error) => [404, 409, 422].includes(error.estado)
