import { dinero, fechaDia } from '../utilidades/formato.js'

// Gráficos hechos a mano con CSS, sin librerías. El dinero llega como texto y se muestra tal cual;
// solo se convierte a número para calcular la altura o el ancho de una barra.
const numero = (texto) => {
  const n = Number(texto)
  return Number.isFinite(n) ? n : 0
}

// Barras del neto por día. El neto puede ser negativo: esas barras cuelgan bajo la línea del cero y llevan rayas,
// así que el color no es la única señal. La tabla de al lado tiene los mismos valores exactos.
export function GraficoNeto({ dias }) {
  const netos = dias.map((d) => numero(d.neto))
  const maximo = Math.max(0, ...netos)
  const minimo = Math.min(0, ...netos)
  const rango = maximo - minimo || 1
  const cero = (maximo / rango) * 100
  const primero = dias[0]
  const ultimo = dias[dias.length - 1]
  const mejor = maximo > 0 ? netos.indexOf(maximo) : -1
  const peor = minimo < 0 ? netos.indexOf(minimo) : -1
  // Hasta un mes cabe el número de cada día; en períodos más largos quedan la primera y la última fecha.
  const conDias = dias.length <= 31
  // En los extremos de un período largo, la cifra se alinea hacia adentro para no salirse del gráfico.
  const lado = (i) => {
    if (dias.length < 10) return ''
    if (i < dias.length * 0.06) return ' al-inicio'
    return i >= dias.length * 0.94 ? ' al-final' : ''
  }
  const resumen = `Gráfico de barras del neto de cada día, del ${fechaDia(primero.fecha)} al ${fechaDia(ultimo.fecha)}. Los valores exactos están abajo, en «Ver datos en tabla».`

  return (
    <figure className="grafico" aria-label={resumen}>
      <div className="grafico-cuerpo">
        <div className={`grafico-barras${dias.length > 62 ? ' denso' : ''}`} aria-hidden="true">
          <div className="grafico-lienzo">
            <div className="grafico-cero" style={{ top: `${cero}%` }}>
              <span>0</span>
            </div>
            {dias.map((dia, i) => {
              const valor = netos[i]
              const negativo = valor < 0
              const arriba = negativo ? cero : ((maximo - valor) / rango) * 100
              return (
                <div className="grafico-dia" key={dia.fecha} title={`${fechaDia(dia.fecha)}: neto ${dinero(dia.neto)}`}>
                  {valor !== 0 && (
                    <span className={`grafico-barra${negativo ? ' negativa' : ''}`} style={{ top: `${arriba}%`, height: `${(Math.abs(valor) / rango) * 100}%` }} />
                  )}
                  {(i === mejor || i === peor) && (
                    <span className={`grafico-valor${negativo ? ' negativo' : ''}${lado(i)}`} style={negativo ? { top: '100%' } : { bottom: `${100 - arriba}%` }}>
                      {dia.neto}
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>
      {conDias && (
        <div className={`grafico-dias${dias.length > 16 ? ' muchos' : ''}`} aria-hidden="true">
          {dias.map((d) => (
            <span key={d.fecha}>{Number(d.fecha.slice(8))}</span>
          ))}
        </div>
      )}
      <figcaption className="grafico-ejes">
        <span>{fechaDia(primero.fecha)}</span>
        {dias.length > 1 && <span>{fechaDia(ultimo.fecha)}</span>}
      </figcaption>
      <p className="leyenda">
        {maximo === 0 && minimo === 0 && 'El neto de todos los días es cero: lo devuelto iguala a lo vendido.'}
        {maximo > 0 && <>Mejor día: {fechaDia(dias[netos.indexOf(maximo)].fecha)}, neto {dinero(dias[netos.indexOf(maximo)].neto)}. </>}
        {minimo < 0 && <>Peor día: {fechaDia(dias[netos.indexOf(minimo)].fecha)}, neto {dinero(dias[netos.indexOf(minimo)].neto)}.</>}
      </p>
      <p className="leyenda">
        <span className="clave-barra" aria-hidden="true" /> Neto positivo (ventas menos devoluciones){' '}
        <span className="clave-barra negativa" aria-hidden="true" /> Neto negativo, bajo la línea del cero
      </p>
    </figure>
  )
}

// Barras horizontales: cada fila lleva su nombre y el valor escrito. `filas`: [{ clave, nombre, detalle, unidades }].
export function BarrasHorizontales({ filas, etiqueta, unidad = 'unidades' }) {
  const mayor = Math.max(1, ...filas.map((f) => numero(f.unidades)))
  return (
    <ol className="barras-h" aria-label={etiqueta}>
      {filas.map((f) => (
        <li key={f.clave}>
          <span className="barras-h-nombre">
            {f.nombre}
            {f.detalle && <small>{f.detalle}</small>}
          </span>
          <span className="barras-h-pista" aria-hidden="true">
            <span className="barras-h-barra" style={{ width: `${Math.max(2, (numero(f.unidades) / mayor) * 100)}%` }} />
          </span>
          <span className="barras-h-valor">
            <strong>{f.unidades}</strong> {f.unidades === 1 ? 'unidad' : unidad}
          </span>
        </li>
      ))}
    </ol>
  )
}

// Ganancia por producto: mismas barras horizontales, con el dinero escrito tal como lo manda la API. Una ganancia negativa
// lleva rayas y la palabra «Pérdida», así que el color no es la única señal. `filas`: [{ producto_id, producto, unidades, ganancia }].
export function BarrasGanancia({ filas, etiqueta }) {
  const mayor = Math.max(0, ...filas.map((f) => Math.abs(numero(f.ganancia))))
  return (
    <ol className="barras-h" aria-label={etiqueta}>
      {filas.map((f) => {
        const valor = numero(f.ganancia)
        const negativa = valor < 0
        return (
          <li key={f.producto_id}>
            <span className="barras-h-nombre">
              {f.producto}
              <small>n.º {f.producto_id}</small>
            </span>
            <span className="barras-h-pista" aria-hidden="true">
              {valor !== 0 && <span className={`barras-h-barra${negativa ? ' negativa' : ''}`} style={{ width: `${Math.max(2, (Math.abs(valor) / mayor) * 100)}%` }} />}
            </span>
            <span className={`barras-h-valor${negativa ? ' negativo' : ''}`}>
              <strong>{dinero(f.ganancia)}</strong>
              {negativa && <small>Pérdida</small>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
