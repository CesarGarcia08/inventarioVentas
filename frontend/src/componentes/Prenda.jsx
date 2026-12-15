import { useId } from 'react'
import { colorDe, DIBUJOS, esOscuro, tipoDePrenda } from '../utilidades/prendas.js'

// Dibujo decorativo de una prenda (siempre aria-hidden: el nombre y el color van en texto al lado).
// `categoria` elige el dibujo; `tono` (un color en hexadecimal) manda sobre `color`; `color` es el nombre del color de la variante (desconocido o ausente: tono neutro).
export default function Prenda({ categoria, color, tono, colgada = false, className = '' }) {
  const id = useId().replace(/:/g, '')
  const dibujo = DIBUJOS[tipoDePrenda(categoria)]
  const hex = tono ?? colorDe(color).hex
  const oscuro = esOscuro(hex)
  const costura = oscuro ? '#ffffff80' : '#0a102680'
  const caja = colgada ? '0 -18 64 82' : '0 4 64 58'
  return (
    <svg className={`prenda ${className}`.trim()} viewBox={caja} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`v${id}`} x1="0" x2="1">
          <stop offset="0" stopColor="#0b1230" stopOpacity=".28" />
          <stop offset=".3" stopColor="#fff" stopOpacity=".14" />
          <stop offset=".6" stopColor="#fff" stopOpacity="0" />
          <stop offset="1" stopColor="#0b1230" stopOpacity=".32" />
        </linearGradient>
        <clipPath id={`c${id}`}>
          <path d={dibujo.cuerpo} />
        </clipPath>
      </defs>
      {colgada && (
        <g fill="none" stroke="#f3f5fa" strokeWidth="2" strokeLinecap="round">
          <path d="M32 0V-6c0-3 5-3 5-7a5 5 0 0 0-10 0" />
          <path d="M32 0 17 11M32 0l15 11" />
        </g>
      )}
      <path d={dibujo.cuerpo} fill={hex} stroke="#0a1026" strokeOpacity=".4" strokeWidth="1" strokeLinejoin="round" />
      <g clipPath={`url(#c${id})`}>
        <rect width="64" height="64" fill={`url(#v${id})`} />
        {dibujo.sombras?.map((d) => <path key={d} d={d} fill="#0a1026" fillOpacity=".22" />)}
      </g>
      {dibujo.lineas?.map((d) => <path key={d} d={d} fill="none" stroke={costura} strokeWidth="1.2" strokeLinejoin="round" strokeLinecap="round" />)}
      {dibujo.hilos?.map((d) => <path key={d} d={d} fill="none" stroke="#f0bd58" strokeWidth="1.1" strokeDasharray="2.4 1.6" strokeLinecap="round" />)}
    </svg>
  )
}
