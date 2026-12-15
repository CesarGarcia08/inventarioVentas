import { useId } from 'react'
import { colorDe, DIBUJOS, esOscuro, tipoDePrenda } from '../utilidades/prendas.js'

// Dibujo decorativo de una prenda (siempre aria-hidden: el nombre, el color y el stock van en texto al lado).
// `categoria` elige el dibujo y, si no alcanza, `nombre`; `tono` (hexadecimal) manda sobre `color`, que es el nombre del
// color de la variante (desconocido o ausente: tono neutro). `agotada` dibuja solo la silueta punteada.
export default function Prenda({ categoria, nombre, color, tono, colgada = false, agotada = false, className = '' }) {
  const id = useId().replace(/:/g, '')
  const dibujo = DIBUJOS[tipoDePrenda(categoria, nombre)]
  const hex = tono ?? colorDe(color).hex
  const oscuro = esOscuro(hex)
  const bordeClaro = colgada && oscuro // sobre la mezclilla, una prenda oscura necesita un borde claro para verse
  const costura = oscuro ? '#ffffff80' : '#0a102680'
  return (
    <svg className={`prenda ${className}`.trim()} viewBox={colgada ? '0 -21 64 80' : '2 4 60 58'} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`v${id}`} x1="0" x2="1">
          <stop offset="0" stopColor="#0b1230" stopOpacity=".28" />
          <stop offset=".3" stopColor="#fff" stopOpacity=".14" />
          <stop offset=".6" stopColor="#fff" stopOpacity="0" />
          <stop offset="1" stopColor="#0b1230" stopOpacity=".32" />
        </linearGradient>
        <clipPath id={`c${id}`}>
          <path d={dibujo.cuerpo} clipRule="evenodd" />
        </clipPath>
      </defs>
      {colgada && (
        <g fill="none" stroke="#f3f5fa" strokeWidth="2" strokeLinecap="round">
          <path d={`M32 ${dibujo.suelto ?? 0}V-6c0-3 5-3 5-7a5 5 0 0 0-10 0`} />
          {!dibujo.suelto && <path d="M32 0 17 11M32 0l15 11" />}
        </g>
      )}
      {agotada ? (
        <path d={dibujo.cuerpo} fill="#141f3d" fillOpacity=".38" fillRule="evenodd" stroke="#fff" strokeWidth="1.5" strokeDasharray="3.2 2.2" strokeLinejoin="round" />
      ) : (
        <>
          <path d={dibujo.cuerpo} fill={hex} fillRule="evenodd" stroke={bordeClaro ? '#c6d0e8' : '#0a1026'} strokeOpacity={bordeClaro ? 0.75 : 0.45} strokeWidth="1" strokeLinejoin="round" />
          <g clipPath={`url(#c${id})`}>
            <rect x="-4" width="72" height="64" fill={`url(#v${id})`} />
            {dibujo.sombras?.map((d) => <path key={d} d={d} fill="#0a1026" fillOpacity=".22" />)}
          </g>
          {dibujo.lineas?.map((d) => <path key={d} d={d} fill="none" stroke={costura} strokeWidth="1.3" strokeLinejoin="round" strokeLinecap="round" />)}
          {dibujo.hilos?.map((d) => <path key={d} d={d} fill="none" stroke={oscuro ? '#f0bd58' : '#a86f0c'} strokeWidth="1.1" strokeDasharray="2.4 1.6" strokeLinecap="round" />)}
          {dibujo.hebilla && <path d={dibujo.hebilla} fill="none" stroke="#e2b04a" strokeWidth="2.4" />}
        </>
      )}
    </svg>
  )
}
