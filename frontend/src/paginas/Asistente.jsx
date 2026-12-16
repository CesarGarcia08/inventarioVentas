import { useEffect, useRef, useState } from 'react'
import { asistente } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import DatosHerramienta from '../componentes/DatosHerramienta.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { useEnvio, useTitulo } from '../utilidades/hooks.js'

const MAXIMO = 1000
// Preguntas probadas con qwen2.5:3b: con otra redacción el modelo a veces no consulta ningún dato.
const SUGERIDAS = [
  '¿Qué productos hay que reponer porque tienen stock bajo?',
  '¿Qué tallas de jeans se vendieron más este mes?',
  '¿Cuánto vendimos este mes, restando las devoluciones?',
  '¿Cuánto vale el inventario actual?',
]

function ErrorAsistente({ error, alReintentar }) {
  let titulo = 'No se pudo consultar al asistente'
  let ayuda = null
  if (error.estado === 503) {
    titulo = 'El asistente no está disponible'
    ayuda = ' Puede estar apagado o atendiendo otra pregunta. Espera un momento y vuelve a intentarlo.'
  } else if (error.estado === 504) {
    titulo = 'El asistente tardó demasiado'
    ayuda = ' Vuelve a intentarlo, o prueba con una pregunta más corta.'
  }
  return (
    <Aviso
      tipo="error"
      titulo={titulo}
      enfocar
      acciones={
        <button className="btn" type="button" onClick={alReintentar}>
          Reintentar
        </button>
      }
    >
      {error.mensaje}
      {ayuda}
      {' '}Tu pregunta sigue en el cuadro.
    </Aviso>
  )
}

export default function Asistente() {
  useTitulo('Asistente de IA')
  const [pregunta, setPregunta] = useState('')
  const [errorLocal, setErrorLocal] = useState(null)
  const [historial, setHistorial] = useState([])
  const [segundos, setSegundos] = useState(0)
  const { enviando, error, enviar, limpiar } = useEnvio()
  const campo = useRef(null)
  const nuevo = useRef(null)
  const control = useRef(null)
  const contador = useRef(0)

  // Mientras espera, cuenta los segundos con el reloj (no sumando ticks, que se atrasan en una pestaña oculta).
  useEffect(() => {
    if (!enviando) return undefined
    const inicio = Date.now()
    const id = setInterval(() => setSegundos(Math.floor((Date.now() - inicio) / 1000)), 1000)
    return () => clearInterval(id)
  }, [enviando])
  // Al salir de la pantalla se cancela la espera.
  useEffect(() => () => control.current?.abort(), [])
  // Cuando llega una respuesta, el foco pasa a ella.
  useEffect(() => {
    if (historial.length > 0) nuevo.current?.focus()
  }, [historial.length])

  // Cuenta caracteres como el backend (un emoji es uno), no unidades UTF-16.
  const largo = [...pregunta.trim()].length
  const camposApi = camposDeError(error)
  const errorCampo = errorLocal ?? camposApi.pregunta ?? null

  async function consultar() {
    if (enviando) return
    if (largo === 0) {
      setErrorLocal('Escribe una pregunta.')
      campo.current?.focus()
      return
    }
    if (largo > MAXIMO) {
      setErrorLocal(`La pregunta tiene ${largo} caracteres; el máximo es ${MAXIMO}.`)
      campo.current?.focus()
      return
    }
    setErrorLocal(null)
    setSegundos(0)
    limpiar()
    const textoEnviado = pregunta.trim()
    control.current = new AbortController()
    const respuesta = await enviar(() => asistente.consultar(textoEnviado, { signal: control.current.signal }))
    if (!respuesta) return
    contador.current += 1
    setHistorial((anterior) => [{ id: contador.current, pregunta: textoEnviado, respuesta }, ...anterior])
    setPregunta('')
  }

  return (
    <section className="pantalla" aria-labelledby="t-asis">
      <div className="cabecera">
        <h1 id="t-asis">Asistente de IA</h1>
      </div>
      <p className="ayuda">
        Pregunta en tus palabras por el stock, las ventas, los más vendidos o el valor del inventario. Cada pregunta es independiente: el asistente no recuerda las anteriores.
      </p>
      <form
        className="tarjeta"
        aria-label="Hacer una pregunta"
        onSubmit={(e) => {
          e.preventDefault()
          consultar()
        }}
        noValidate
      >
        <Campo
          id="a-pregunta"
          etiqueta="Tu pregunta"
          requerido
          error={errorCampo}
          ayuda={
            <>
              Enter envía; Shift+Enter hace un salto de línea.{' '}
              <span className={largo > MAXIMO ? 'excede' : undefined}>
                {largo} de {MAXIMO} caracteres.
              </span>
            </>
          }
        >
          {(p) => (
            <textarea
              {...p}
              ref={campo}
              rows={3}
              value={pregunta}
              readOnly={enviando}
              onChange={(e) => {
                setPregunta(e.target.value)
                setErrorLocal(null)
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  consultar()
                }
              }}
            />
          )}
        </Campo>
        <div role="group" aria-label="Preguntas de ejemplo" className="sugeridas">
          <span className="ayuda">Prueba con:</span>
          {SUGERIDAS.map((texto) => (
            <button
              key={texto}
              type="button"
              className="btn btn-sec btn-chico"
              disabled={enviando}
              onClick={() => {
                setPregunta(texto)
                setErrorLocal(null)
                campo.current?.focus()
              }}
            >
              {texto}
            </button>
          ))}
        </div>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Consultando…' : 'Preguntar'}
          </button>
        </div>
        {/* Región para lectores de pantalla: solo cambia al empezar y al terminar, no cada segundo. */}
        <p className="solo-lector" role="status">
          {enviando ? 'Consultando al asistente. Puede tardar cerca de 2 minutos.' : ''}
        </p>
      </form>

      {enviando && (
        <div className="espera tarjeta">
          <span className="indicador-espera" aria-hidden="true" />
          <div>
            <strong>Consultando al asistente…</strong>
            <p>
              Puede tardar cerca de 2 minutos. No cierres esta pantalla.{' '}
              <span aria-hidden="true" className="segundos">Van {segundos} s.</span>
            </p>
          </div>
        </div>
      )}
      {error && !enviando && !(error.estado === 422 && camposApi.pregunta) && <ErrorAsistente error={error} alReintentar={consultar} />}

      {historial.length > 0 && (
        <div className="respuestas">
          <h2>Respuestas</h2>
          <p className="ayuda">Quedan solo en esta pantalla: si sales, se pierden.</p>
          {historial.map((h, i) => (
            <article key={h.id} className="tarjeta respuesta" aria-label={`Respuesta a la pregunta ${historial.length - i}`} tabIndex={-1} ref={i === 0 ? nuevo : undefined}>
              <p className="pregunta-hecha">
                <span className="ayuda">Tu pregunta</span>
                <span className="texto-plano">{h.pregunta}</span>
              </p>
              <h3>Respuesta del asistente</h3>
              <p className="texto-plano">{h.respuesta.respuesta}</p>
              {h.respuesta.herramientas_usadas?.length > 0 && (
                <p className="nota-ia">La IA eligió qué consultar y el sistema escribió las cifras con los datos de la base. Revisa que la consulta sea la que querías.</p>
              )}
              <h3>Datos reales de la base</h3>
              {Array.isArray(h.respuesta.herramientas_usadas) && h.respuesta.herramientas_usadas.length > 0 ? (
                h.respuesta.herramientas_usadas.map((herramienta, n) => <DatosHerramienta key={n} herramienta={herramienta} />)
              ) : (
                <p className="ayuda">El asistente no consultó ningún dato de la tienda, así que no hay nada que comprobar.</p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
