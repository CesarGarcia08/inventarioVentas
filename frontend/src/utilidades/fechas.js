// Fechas de calendario ("2026-12-31") calculadas en la zona de la tienda, no en la del equipo.
const ZONA = 'America/Panama'
const FORMATO = /^(\d{4})-(\d{2})-(\d{2})$/

// Hoy en Panamá como AAAA-MM-DD. Panamá no cambia de hora en el año, pero la zona se pide igual al navegador.
export function hoyPanama(ahora = new Date()) {
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat('en-US', { timeZone: ZONA, year: 'numeric', month: '2-digit', day: '2-digit' })
      .formatToParts(ahora)
      .map((p) => [p.type, p.value]),
  )
  return `${partes.year}-${partes.month}-${partes.day}`
}

function aUtc(texto) {
  const m = FORMATO.exec(texto)
  return m ? Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null
}
const aTexto = (ms) => new Date(ms).toISOString().slice(0, 10)

export function sumarDias(texto, dias) {
  const base = aUtc(texto)
  return base === null ? null : aTexto(base + dias * 86_400_000)
}

// "2026-12-15" -> "Martes 15 de diciembre de 2026"
export function fechaLarga(texto) {
  const dia = new Intl.DateTimeFormat('es-ES', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(aUtc(texto))
  return (dia.charAt(0).toUpperCase() + dia.slice(1)).replace(',', '')
}
export const nombreDelMes = (texto) => new Intl.DateTimeFormat('es-ES', { timeZone: 'UTC', month: 'long' }).format(aUtc(texto))

export const primerDiaDelMes = (texto) => `${texto.slice(0, 8)}01`

export function mesAnterior(texto) {
  const ultimo = sumarDias(primerDiaDelMes(texto), -1)
  return { desde: primerDiaDelMes(ultimo), hasta: ultimo }
}

// Accesos rápidos del reporte. Todos terminan en un rango explícito (desde, hasta).
export function rangosRapidos(hoy) {
  const pasado = mesAnterior(hoy)
  return [
    { clave: 'hoy', texto: 'Hoy', desde: hoy, hasta: hoy },
    { clave: '7', texto: 'Últimos 7 días', desde: sumarDias(hoy, -6), hasta: hoy },
    { clave: 'mes', texto: 'Este mes', desde: primerDiaDelMes(hoy), hasta: hoy },
    { clave: 'pasado', texto: 'Mes pasado', desde: pasado.desde, hasta: pasado.hasta },
  ]
}

// Cuántos días (inclusivos) hay entre dos fechas válidas; null si alguna no lo es.
export function diasEntre(desde, hasta) {
  const a = aUtc(desde)
  const b = aUtc(hasta)
  return a === null || b === null ? null : Math.round((b - a) / 86_400_000) + 1
}
