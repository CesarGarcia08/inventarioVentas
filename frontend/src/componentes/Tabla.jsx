import { useEffect, useRef } from 'react'

// Escribe de forma explícita los roles ARIA de una tabla (y, opcionalmente, la etiqueta de cada celda para la vista de
// tarjetas). Así el lector de pantalla sigue leyendo una tabla aunque el CSS cambie su presentación en celular.
export function aplicarRolesDeTabla(tabla, { etiquetas = true } = {}) {
  tabla.setAttribute('role', 'table')
  tabla.querySelectorAll('thead, tbody, tfoot').forEach((grupo) => grupo.setAttribute('role', 'rowgroup'))
  tabla.querySelectorAll('tr').forEach((fila) => fila.setAttribute('role', 'row'))
  tabla.querySelectorAll('thead th').forEach((c) => c.setAttribute('role', 'columnheader'))
  tabla.querySelectorAll('tbody th').forEach((c) => c.setAttribute('role', 'rowheader'))
  tabla.querySelectorAll('td').forEach((c) => c.setAttribute('role', 'cell'))
  if (!etiquetas) return
  const encabezados = [...tabla.querySelectorAll('thead th')].map((th) => th.textContent.trim())
  tabla.querySelectorAll('tbody tr').forEach((fila) => {
    ;[...fila.children].forEach((celda, i) => {
      if (!celda.hasAttribute('data-etiqueta')) celda.setAttribute('data-etiqueta', encabezados[i] ?? '')
    })
  })
}

export function useRolesDeTabla(ref, opciones) {
  useEffect(() => {
    if (ref.current) aplicarRolesDeTabla(ref.current, opciones)
  })
}

// Tabla con desplazamiento horizontal en pantallas anchas y, en pantallas angostas, una tarjeta por fila
// (la etiqueta de cada valor sale del encabezado de su columna, así no se corta nada).
export default function Tabla({ etiqueta, children, estilo, compacta = false, clase = '' }) {
  const ref = useRef(null)
  useRolesDeTabla(ref)
  return (
    <div className="tabla-wrap" tabIndex={0} role="region" aria-label={etiqueta} style={estilo}>
      <table ref={ref} role="table" className={`tabla-tarjetas${compacta ? ' tabla-compacta' : ''}${clase ? ` ${clase}` : ''}`}>
        {children}
      </table>
    </div>
  )
}
