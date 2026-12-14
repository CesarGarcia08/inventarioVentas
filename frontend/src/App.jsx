import { useCallback, useEffect, useState } from 'react'

const MENSAJES = {
  ok: 'El sistema funciona: la API y la base de datos responden.',
  degradado: 'La API responde, pero la base de datos no está disponible.',
  error: 'No se pudo consultar la API. Verifica que el backend esté en ejecución.',
}

// Consulta /api/salud. Devuelve 'ok', 'degradado' o lanza un error si la API no responde bien.
async function consultarSalud(signal) {
  const respuesta = await fetch('/api/salud', { signal })
  // El backend responde 503 con un JSON válido cuando PostgreSQL está caída.
  if (respuesta.ok || respuesta.status === 503) {
    const datos = await respuesta.json()
    if (datos.estado === 'ok' || datos.estado === 'degradado') {
      return datos.estado
    }
  }
  throw new Error(`Respuesta inesperada de la API (${respuesta.status})`)
}

export default function App() {
  const [estado, setEstado] = useState('cargando')
  const [intento, setIntento] = useState(0)

  const reintentar = useCallback(() => {
    setEstado('cargando')
    setIntento((n) => n + 1)
  }, [])

  useEffect(() => {
    const control = new AbortController()
    consultarSalud(control.signal)
      .then(setEstado)
      .catch((error) => {
        if (error.name === 'AbortError') return
        console.error('Fallo al consultar la salud de la API:', error)
        setEstado('error')
      })
    return () => control.abort()
  }, [intento])

  return (
    <main>
      <h1>Percha</h1>
      <p>Inventario y ventas de la tienda de ropa.</p>
      {estado === 'cargando' ? (
        <p className="estado" role="status">
          Consultando el estado del sistema...
        </p>
      ) : (
        <p className={`estado ${estado}`} role={estado === 'ok' ? 'status' : 'alert'}>
          {MENSAJES[estado]}
        </p>
      )}
      {estado !== 'cargando' && estado !== 'ok' && (
        <button type="button" onClick={reintentar}>
          Reintentar
        </button>
      )}
    </main>
  )
}
