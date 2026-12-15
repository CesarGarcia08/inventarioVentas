// Etiqueta de cartón que cuelga del riel con un cordón (la misma idea que el formulario de inicio de sesión).
// `hilo`: en mostaza, para la que más importa de la fila.
export default function Etiqueta({ hilo = false, children }) {
  return (
    <div className={`etq${hilo ? ' etq-hilo' : ''}`}>
      <svg viewBox="0 0 36 56" aria-hidden="true">
        <path d="M18 46C6 34 8 14 16 4M18 46C30 34 28 14 20 4" fill="none" stroke="#f3ead6" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="18" cy="46" r="6" fill="#22345f" stroke="#fff3cf" strokeWidth="3" />
      </svg>
      <div className="etq-papel">
        <div>{children}</div>
      </div>
    </div>
  )
}
