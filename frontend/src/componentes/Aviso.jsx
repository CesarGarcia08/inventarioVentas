import { useEffect, useRef } from 'react'
import { describir404 } from '../utilidades/errores.js'

const ICONOS = {
  error: 'M12 4 2.5 20h19ZM12 10v4M12 17h.01',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v5M12 8h.01',
  ok: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM8 12.5l2.7 2.7L16 9.5',
}
const ROLES = { error: 'alert', info: 'status', ok: 'status' }

export function Aviso({ tipo = 'info', titulo, children, acciones, enfocar = false }) {
  const ref = useRef(null)
  useEffect(() => {
    if (enfocar) ref.current?.focus()
  }, [enfocar])
  return (
    <div className={`aviso aviso-${tipo}`} role={ROLES[tipo]} ref={ref} tabIndex={enfocar ? -1 : undefined}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d={ICONOS[tipo]} />
      </svg>
      <div>
        {titulo && <strong>{titulo}</strong>}
        {children}
        {acciones && <div className="botones">{acciones}</div>}
      </div>
    </div>
  )
}

function describirItem(item) {
  if (item.sku !== undefined && item.solicitado !== undefined) {
    return `${item.sku}: pediste ${item.solicitado} y hay ${item.disponible}.`
  }
  if (item.sku !== undefined && item.producto !== undefined) return `${item.sku} (${item.producto}).`
  return null
}

// Muestra un ErrorApi: el mensaje de la API, el detalle útil (stock, campos sin lugar en el formulario)
// y mueve el foco al aviso para que lo lean los lectores de pantalla y quien usa el teclado.
export function AvisoError({ error, titulo, camposMostrados = [] }) {
  if (!error) return null
  const detalle = Array.isArray(error.detalle) ? error.detalle : []
  const lineas = []
  for (const item of detalle) {
    if (item && typeof item === 'object' && 'campo' in item) {
      if (!camposMostrados.includes(item.campo)) lineas.push(`${item.campo}: ${item.problema}`)
    } else if (item && typeof item === 'object') {
      const texto = describirItem(item)
      if (texto) lineas.push(texto)
    }
  }
  return (
    <Aviso tipo="error" titulo={titulo} enfocar>
      <span>{describir404(error)?.mensaje ?? error.mensaje}</span>
      {lineas.length > 0 && (
        <ul>
          {lineas.map((linea) => (
            <li key={linea}>{linea}</li>
          ))}
        </ul>
      )}
    </Aviso>
  )
}
