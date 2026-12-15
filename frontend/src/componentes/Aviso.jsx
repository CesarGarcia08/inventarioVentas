import { useEffect, useRef } from 'react'
import { describir404 } from '../utilidades/errores.js'

const ROLES = { error: 'alert', info: 'status', ok: 'status' }

export function Aviso({ tipo = 'info', titulo, children, acciones, enfocar = false }) {
  const ref = useRef(null)
  useEffect(() => {
    if (enfocar) ref.current?.focus()
  }, [enfocar])
  return (
    <div className={`aviso aviso-${tipo}`} role={ROLES[tipo]} ref={ref} tabIndex={enfocar ? -1 : undefined}>
      {titulo && <strong>{titulo}</strong>}
      {children}
      {acciones && <div className="botones">{acciones}</div>}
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
