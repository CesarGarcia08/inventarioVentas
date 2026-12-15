// Formato de lo que devuelve la API. El dinero llega como texto y se muestra tal cual, sin convertirlo a número.
export const dinero = (texto) => `B/. ${texto}`

// es-ES da día/mes/año como se escribe en Panamá; la zona fija evita que dependa del reloj del equipo.
const zona = 'America/Panama'

export function fechaHora(iso) {
  if (!iso) return '—'
  return new Intl.DateTimeFormat('es-ES', {
    timeZone: zona,
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  })
    .format(new Date(iso))
    .replace(/[\u202f\u00a0]/g, ' ')
}

export function fecha(iso) {
  if (!iso) return '—'
  return new Intl.DateTimeFormat('es-ES', {
    timeZone: zona,
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(new Date(iso))
}

export const TIPOS_MOVIMIENTO = {
  inventario_inicial: 'Inventario inicial',
  entrada_compra: 'Entrada por compra',
  venta: 'Venta',
  devolucion: 'Devolución',
  ajuste_dano: 'Ajuste por daño',
  ajuste_extravio: 'Ajuste por extravío',
  ajuste_conteo: 'Ajuste por conteo',
}

// Porcentaje sin ceros de más: "25.00" -> "25", "12.50" -> "12.5". Solo recorta el texto.
export const porcentaje = (texto) => String(texto).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '')

export function situacionStock(variante) {
  if (variante.stock === 0) return { clase: 'agotado', texto: 'Agotado' }
  if (variante.stock <= variante.stock_minimo) return { clase: 'bajo', texto: 'Stock bajo' }
  return { clase: 'ok', texto: 'Stock suficiente' }
}

export function mayuscula(texto) {
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : texto
}

// Fecha de calendario ("2026-12-31", sin hora ni zona) como día/mes/año. No pasa por Date para que la zona horaria no la mueva un día.
export function fechaDia(texto) {
  const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(texto ?? '')
  return partes ? `${partes[3]}/${partes[2]}/${partes[1]}` : '—'
}

// Descuento mostrado como resta; sin descuento (la API manda "0.00"), una raya. Solo compara el texto, no calcula.
export const descuentoTexto = (monto) => (monto === '0.00' ? '—' : `−${dinero(monto)}`)
