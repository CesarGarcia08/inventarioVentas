import { Link } from 'react-router-dom'
import PerchaVacia from './PerchaVacia.jsx'
import { describir404 } from '../utilidades/errores.js'
import { Aviso } from './Aviso.jsx'

export function Cargando({ texto = 'Cargando…', filas = 5, columnas = 3 }) {
  return (
    <div>
      <p role="status">
        <strong className="cargando-texto">{texto}</strong>{' '}
        <span className="ayuda">Esto debería tardar unos segundos.</span>
      </p>
      <div className="tabla-wrap" aria-busy="true">
        <span className="cosiendo" />
        <table>
          <caption className="solo-lector">{texto}</caption>
          <tbody>
            {Array.from({ length: filas }, (_, i) => (
              <tr key={i}>
                {Array.from({ length: columnas }, (_, j) => (
                  <td key={j}>
                    <span className="esqueleto" style={{ width: `${40 + ((i * 7 + j * 13) % 45)}%` }} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function EstadoVacio({ titulo, texto, children }) {
  return (
    <div className="estado-panel">
      <PerchaVacia />
      <h2>{titulo}</h2>
      {texto && <p>{texto}</p>}
      {children && <div className="botones">{children}</div>}
    </div>
  )
}

// Error al cargar datos: distingue "el servidor no responde" de cualquier otro error de la API.
export function ErrorCarga({ error, alReintentar }) {
  const titulo = error.esRed ? 'No se pudo conectar con el servidor' : 'No se pudo cargar la información'
  const noExiste = describir404(error)
  return (
    <Aviso
      tipo="error"
      titulo={titulo}
      acciones={
        <>
          <button className="btn" type="button" onClick={alReintentar}>
            Reintentar
          </button>
          {error.estado === 404 && (
            <Link className="btn btn-sec" to={noExiste?.ruta ?? '/productos'}>
              {noExiste?.enlace ?? 'Ir a productos'}
            </Link>
          )}
        </>
      }
    >
      {error.esRed
        ? 'Revisa que el servidor esté encendido y que la conexión funcione. No se perdió nada de lo ya guardado.'
        : (noExiste?.mensaje ?? error.mensaje)}
    </Aviso>
  )
}
