import { Link, useSearchParams } from 'react-router-dom'
import { EstadoVacio } from './Estados.jsx'

// Paginación con la respuesta de la API ({total, pagina, tamano}). La página vive en la URL (?pagina=2).
// Si se pide una página que ya no existe (pero sí hay datos), se ofrece ir a la última.
export function PaginaFueraDeRango({ total, tamano, plural }) {
  const [parametros] = useSearchParams()
  const siguiente = new URLSearchParams(parametros)
  const ultima = Math.max(1, Math.ceil(total / tamano))
  if (ultima === 1) siguiente.delete('pagina')
  else siguiente.set('pagina', String(ultima))
  return (
    <EstadoVacio titulo="Esa página ya no existe" texto={`Hay ${total} ${plural}, repartidos en ${ultima} ${ultima === 1 ? 'página' : 'páginas'}.`}>
      <Link className="btn" to={{ search: siguiente.toString() ? `?${siguiente.toString()}` : '' }}>
        Ir a la última página
      </Link>
    </EstadoVacio>
  )
}

export default function Paginacion({ total, pagina, tamano, nombre, plural }) {
  const [parametros] = useSearchParams()
  const ultima = Math.max(1, Math.ceil(total / tamano))
  const desde = total === 0 ? 0 : (pagina - 1) * tamano + 1
  const hasta = Math.min(total, pagina * tamano)

  const enlace = (n) => {
    const siguiente = new URLSearchParams(parametros)
    if (n === 1) siguiente.delete('pagina')
    else siguiente.set('pagina', String(n))
    const texto = siguiente.toString()
    return { search: texto ? `?${texto}` : '' }
  }

  const numeros = []
  for (let n = Math.max(1, pagina - 2); n <= Math.min(ultima, pagina + 2); n += 1) numeros.push(n)

  return (
    <nav className="paginacion" aria-label={`Paginación de ${plural}`}>
      <span>
        Mostrando {desde} a {hasta} de {total} {total === 1 ? nombre : plural}
      </span>
      {ultima > 1 && (
        <ul>
          <li>
            {pagina > 1 ? (
              <Link to={enlace(pagina - 1)}>Anterior</Link>
            ) : (
              <span className="pag" aria-disabled="true">
                Anterior
              </span>
            )}
          </li>
          {numeros.map((n) => (
            <li key={n}>
              <Link
                to={enlace(n)}
                aria-current={n === pagina ? 'page' : undefined}
                aria-label={n === pagina ? `Página ${n}, página actual` : `Ir a la página ${n}`}
              >
                {n}
              </Link>
            </li>
          ))}
          <li>
            {pagina < ultima ? (
              <Link to={enlace(pagina + 1)}>Siguiente</Link>
            ) : (
              <span className="pag" aria-disabled="true">
                Siguiente
              </span>
            )}
          </li>
        </ul>
      )}
    </nav>
  )
}
