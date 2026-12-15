// Campo de formulario accesible: etiqueta asociada, ayuda y error unidos al control con aria-describedby.
// `children` recibe las propiedades que debe llevar el control (id, aria-invalid, aria-describedby).
export default function Campo({ id, etiqueta, requerido = false, ayuda, error, children, className = '' }) {
  const ids = [ayuda ? `${id}-ayuda` : null, error ? `${id}-error` : null].filter(Boolean)
  const propiedades = {
    id,
    'aria-invalid': error ? 'true' : undefined,
    'aria-describedby': ids.length ? ids.join(' ') : undefined,
    'aria-required': requerido ? 'true' : undefined,
  }
  return (
    <div className={`campo ${className}`.trim()}>
      <label htmlFor={id}>
        {etiqueta}
        {requerido && (
          <>
            {' '}
            <span className="requerido" aria-hidden="true">
              *
            </span>
          </>
        )}
      </label>
      {children(propiedades)}
      {ayuda && (
        <span className="ayuda" id={`${id}-ayuda`}>
          {ayuda}
        </span>
      )}
      {error && (
        <span className="error-campo" id={`${id}-error`}>
          Error: {error}
        </span>
      )}
    </div>
  )
}

export function CampoDinero({ id, etiqueta, valor, alCambiar, error, requerido, ayuda }) {
  return (
    <Campo id={id} etiqueta={etiqueta} requerido={requerido} error={error} ayuda={ayuda}>
      {(p) => (
        <div className="dinero-campo">
          <span aria-hidden="true">B/.</span>
          <input {...p} type="text" inputMode="decimal" autoComplete="off" value={valor} onChange={(e) => alCambiar(e.target.value)} />
        </div>
      )}
    </Campo>
  )
}
