import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ventas, variantes } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { ErrorCarga } from '../componentes/Estados.jsx'
import Prenda from '../componentes/Prenda.jsx'
import TotalesVenta from '../componentes/TotalesVenta.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { borrarBorradorVenta, guardarBorradorVenta, leerBorradorVenta, MAX_LINEAS_VENTA } from '../utilidades/borradores.js'
import { aEntero, comoErrorApi, esDeNegocio, esIncierto } from '../utilidades/errores.js'
import { dinero, fechaHora, situacionStock } from '../utilidades/formato.js'
import { useCargar, useTitulo } from '../utilidades/hooks.js'
import { interpretarErrorVenta, nombrePrenda } from '../utilidades/ventas.js'

const MAXIMO = 2147483647
const cantidadValida = (texto) => {
  const n = aEntero(texto)
  return n !== null && n >= 1 && n <= MAXIMO ? n : null
}
const lineaDe = (v) => ({
  variante_id: v.id, cantidad: '1', sku: v.sku, producto: v.producto.nombre, talla: v.talla, color: v.color, categoria: v.categoria.nombre,
})

// Si se corta la conexión al confirmar, la venta pudo guardarse: se enseñan las últimas ventas para que la persona
// compruebe antes de decidir si vuelve a confirmar.
function RevisarVentas({ alVaciar, alReintentar }) {
  const recientes = useCargar(() => ventas.listar({ pagina: 1, tamano: 5 }), 'recientes')
  return (
    <Aviso
      tipo="error"
      titulo="No sabemos si la venta se guardó"
      enfocar
      acciones={
        <>
          <button className="btn btn-sec" type="button" onClick={alVaciar}>
            Sí aparece: vaciar el carrito
          </button>
          <button className="btn" type="button" onClick={alReintentar}>
            No aparece: confirmar de nuevo
          </button>
        </>
      }
    >
      <p>Se cortó la conexión justo al confirmar. Antes de intentarlo otra vez, revisa si la venta ya aparece entre las más recientes.</p>
      {recientes.cargando && <p role="status">Buscando las ventas más recientes…</p>}
      {recientes.error && (
        <p>
          No se pudo consultar la lista ({recientes.error.mensaje}). Cuando vuelva la conexión, abre{' '}
          <Link to="/ventas">Ventas</Link> y revisa antes de repetir la venta; tu carrito se conserva.
        </p>
      )}
      {recientes.datos && recientes.datos.items.length === 0 && <p>Todavía no hay ventas registradas.</p>}
      {recientes.datos && recientes.datos.items.length > 0 && (
        <ul aria-label="Ventas más recientes">
          {recientes.datos.items.map((v) => (
            <li key={v.id}>
              Venta #{v.id}, {fechaHora(v.fecha)}, {v.usuario.nombre}: {dinero(v.total)}
            </li>
          ))}
        </ul>
      )}
    </Aviso>
  )
}

export default function Vender() {
  useTitulo('Nueva venta')
  const { usuario } = useSesion()
  const navegar = useNavigate()
  const [recuperado] = useState(() => leerBorradorVenta(usuario.id))
  const [lineas, setLineas] = useState(() => recuperado?.lineas ?? [])
  const [notas, setNotas] = useState(() => recuperado?.notas ?? '')
  const [anuncio, setAnuncio] = useState('')
  const [limite, setLimite] = useState(false)
  // Hay una venta enviada sin respuesta definitiva (también si la página se recargó): antes de confirmar hay que revisar la lista.
  const [pendiente, setPendiente] = useState(() => Boolean(recuperado?.pendiente))
  const buscador = useRef(null)
  const temporizador = useRef(null)
  const ids = useRef(new Set(recuperado?.lineas.map((l) => l.variante_id)))

  useEffect(() => {
    guardarBorradorVenta(usuario.id, { lineas, notas, pendiente })
    ids.current = new Set(lineas.map((l) => l.variante_id))
  }, [usuario.id, lineas, notas, pendiente])

  // ---- Búsqueda de prendas ----
  const [texto, setTexto] = useState('')
  const [resultados, setResultados] = useState(null) // { q, estado: 'listo' | 'error', items, total, error }
  const secuencia = useRef(0)
  const consulta = texto.trim()

  // Devuelve false si no cabe (el carrito admite hasta 200 prendas distintas, como la API).
  const agregar = useCallback((v) => {
    if (!ids.current.has(v.id) && ids.current.size >= MAX_LINEAS_VENTA) {
      setLimite(true)
      setAnuncio(`El carrito ya tiene ${MAX_LINEAS_VENTA} prendas distintas: no se agregó ${v.producto.nombre}.`)
      return false
    }
    ids.current.add(v.id)
    setLineas((actuales) => {
      const existente = actuales.find((l) => l.variante_id === v.id)
      if (!existente) return [...actuales, lineaDe(v)]
      return actuales.map((l) => (l.variante_id === v.id ? { ...l, cantidad: String((cantidadValida(l.cantidad) ?? 0) + 1) } : l))
    })
    setLimite(false)
    setAnuncio(`${v.producto.nombre} ${v.talla} ${v.color} agregada al carrito.`)
    return true
  }, [])

  const buscar = useCallback(async (q, { agregarExacta = false } = {}) => {
    secuencia.current += 1
    const mia = secuencia.current
    try {
      const r = await variantes.listar({ q, tamano: 8 })
      if (mia !== secuencia.current) return
      const exacta = agregarExacta ? r.items.find((v) => v.sku.toLowerCase() === q.toLowerCase() && v.stock > 0) : null
      if (exacta && agregar(exacta)) {
        setTexto('')
        setResultados(null)
      } else {
        setResultados({ q, estado: 'listo', items: r.items, total: r.total })
      }
    } catch (fallo) {
      if (mia === secuencia.current) setResultados({ q, estado: 'error', error: comoErrorApi(fallo) })
    }
  }, [agregar])

  // Se busca al dejar de escribir; el Enter busca de inmediato y cancela la espera (si no, una búsqueda parcial posterior
  // descartaría la respuesta del Enter y un lector de códigos de barras perdería el artículo).
  useEffect(() => {
    if (!consulta) return undefined
    temporizador.current = setTimeout(() => buscar(consulta), 250)
    return () => clearTimeout(temporizador.current)
  }, [consulta, buscar])

  // ---- Totales del backend ----
  const todasValidas = lineas.length > 0 && lineas.every((l) => cantidadValida(l.cantidad) !== null)
  const clave = useMemo(
    () => (todasValidas ? JSON.stringify(lineas.map((l) => [l.variante_id, cantidadValida(l.cantidad)])) : null),
    [lineas, todasValidas],
  )
  const [intento, setIntento] = useState(0)
  const [calculo, setCalculo] = useState({ clave: null, datos: null, error: null })
  const claveCalculo = clave ? `${clave}#${intento}` : null

  useEffect(() => {
    if (!clave) return undefined
    const control = new AbortController()
    let vigente = true
    const articulos = JSON.parse(clave).map(([variante_id, cantidad]) => ({ variante_id, cantidad }))
    ventas
      .calcular({ articulos, notas: null }, { signal: control.signal })
      .then((datos) => vigente && setCalculo({ clave: `${clave}#${intento}`, datos, error: null }))
      .catch((fallo) => {
        if (vigente && fallo?.name !== 'AbortError') setCalculo({ clave: `${clave}#${intento}`, datos: null, error: comoErrorApi(fallo) })
      })
    return () => {
      vigente = false
      control.abort()
    }
  }, [clave, intento])

  // Solo vale el cálculo del carrito actual: una respuesta vieja nunca se muestra ni habilita confirmar.
  const actual = claveCalculo && calculo.clave === claveCalculo ? calculo : null
  const calculando = Boolean(clave) && !actual
  const totales = actual?.datos ?? null

  // ---- Confirmar ----
  const [enviando, setEnviando] = useState(false)
  const bloqueo = useRef(false)
  const [rechazo, setRechazo] = useState(null) // { id, clave, error } del último intento de confirmar

  // El rechazo se muestra mientras el carrito no cambie. Tras un 404, 409 o 422 se vuelven a pedir los totales: mientras llegan,
  // y si el problema sigue, no se puede confirmar; si ya se resolvió, el aviso lo dice y se puede confirmar de nuevo.
  const rechazoVigente = rechazo && rechazo.clave === clave ? rechazo : null
  const rechazoResuelto = Boolean(rechazoVigente && rechazoVigente.intento !== null && totales)
  const puedeConfirmar = Boolean(totales) && !enviando && !pendiente && lineas.length <= MAX_LINEAS_VENTA

  async function confirmar() {
    if (bloqueo.current || !puedeConfirmar) return
    bloqueo.current = true
    setEnviando(true)
    setRechazo(null)
    // Se anota ANTES de enviar: si la página se recarga o la respuesta no llega, la venta pudo guardarse.
    guardarBorradorVenta(usuario.id, { lineas, notas, pendiente: true })
    setPendiente(true)
    const articulos = JSON.parse(clave).map(([variante_id, cantidad]) => ({ variante_id, cantidad }))
    try {
      const venta = await ventas.crear({ articulos, notas: notas.trim() || null })
      borrarBorradorVenta(usuario.id)
      navegar(`/ventas/${venta.id}`, { state: { registrada: true } })
    } catch (fallo) {
      const error = comoErrorApi(fallo)
      if (esIncierto(error)) return // sigue pendiente de verificar: ni red, ni 5xx (p. ej. 504) dicen si se guardó
      // Respuesta definitiva (4xx): no se guardó nada.
      guardarBorradorVenta(usuario.id, { lineas, notas, pendiente: false })
      setPendiente(false)
      const recalcular = esDeNegocio(error)
      setRechazo({ id: Date.now(), clave, error, intento: recalcular ? intento + 1 : null })
      if (recalcular) setIntento((n) => n + 1) // vuelve a pedir los totales y el stock
    } finally {
      bloqueo.current = false
      setEnviando(false)
    }
  }

  // ---- Edición del carrito ----
  const poner = (id, cantidad) => setLineas((ls) => ls.map((l) => (l.variante_id === id ? { ...l, cantidad } : l)))
  const sumar = (id, delta) =>
    setLineas((ls) => ls.map((l) => (l.variante_id === id ? { ...l, cantidad: String(Math.max(1, (cantidadValida(l.cantidad) ?? 0) + delta)) } : l)))
  const quitar = (id, nombre) => {
    setLineas((ls) => ls.filter((l) => l.variante_id !== id))
    setAnuncio(`${nombre} quitada del carrito.`)
    buscador.current?.focus()
  }
  const vaciar = () => {
    setLineas([])
    setNotas('')
    setRechazo(null)
    setPendiente(false)
    setLimite(false)
    borrarBorradorVenta(usuario.id)
    buscador.current?.focus()
  }

  // ---- Qué mostrar ----
  const errorVigente = rechazoVigente ? rechazoVigente.error : actual?.error
  const interpretado = errorVigente ? interpretarErrorVenta(errorVigente, lineas) : null
  // Un fallo de `calcular` que no es de negocio (sin red, 5xx...) se puede reintentar.
  const calculoReintentable = Boolean(actual?.error) && !esDeNegocio(actual.error)
  const porLinea = new Map((totales?.articulos ?? []).map((a) => [a.variante_id, a]))
  const enCarrito = new Map(lineas.map((l) => [l.variante_id, cantidadValida(l.cantidad)]))
  const hayResultados = resultados && resultados.q === consulta

  return (
    <section className="pantalla" aria-labelledby="t-vender">
      <div className="cabecera">
        <h1 id="t-vender">Nueva venta</h1>
        <div className="acciones">
          <Link className="btn btn-sec" to="/ventas">
            Ver ventas
          </Link>
        </div>
      </div>
      {recuperado && (
        <Aviso tipo="info" titulo="Tu carrito sigue aquí">
          Lo que habías agregado se conserva aunque la sesión venza. Los precios y totales se calculan de nuevo con los datos de hoy.
        </Aviso>
      )}
      {limite && (
        <Aviso tipo="info" titulo="El carrito está lleno">
          Una venta admite hasta {MAX_LINEAS_VENTA} prendas distintas. Confirma esta venta y registra otra para el resto.
        </Aviso>
      )}
      <p className="solo-lector" role="status">
        {anuncio}
      </p>

      <div className="pos">
        <div className="tarjeta pos-busqueda">
          <h2>Buscar prenda</h2>
          <form
            role="search"
            onSubmit={(e) => {
              e.preventDefault()
              clearTimeout(temporizador.current)
              if (consulta) buscar(consulta, { agregarExacta: true })
            }}
          >
            <Campo id="pos-q" etiqueta="SKU o nombre" ayuda="Con un SKU exacto, Enter la agrega al carrito.">
              {(p) => (
                <input {...p} ref={buscador} type="search" autoComplete="off" value={texto} onChange={(e) => setTexto(e.target.value)} />
              )}
            </Campo>
          </form>
          {!consulta && <p className="ayuda">Escribe un SKU o parte del nombre de la prenda.</p>}
          {consulta && !hayResultados && (
            <p role="status" className="ayuda">
              Buscando…
            </p>
          )}
          {hayResultados && resultados.estado === 'error' && <ErrorCarga error={resultados.error} alReintentar={() => buscar(consulta)} />}
          {hayResultados && resultados.estado === 'listo' && resultados.items.length === 0 && (
            <p role="status">No hay prendas con «{consulta}». Revisa el SKU o prueba con otra palabra.</p>
          )}
          {hayResultados && resultados.estado === 'listo' && resultados.items.length > 0 && (
            <>
              <ul className="resultados-pos" aria-label="Prendas encontradas">
                {resultados.items.map((v) => {
                  const estado = situacionStock(v)
                  const etiqueta = `${nombrePrenda({ producto: v.producto.nombre, talla: v.talla, color: v.color })} (${v.sku})`
                  return (
                    <li key={v.id}>
                      <div className="ficha">
                        <Prenda categoria={v.categoria.nombre} color={v.color} />
                      </div>
                      <div className="resultado-info">
                        <strong>{v.producto.nombre}</strong>
                        <span>
                          Talla {v.talla} · {v.color} · <span className="sku">{v.sku}</span>
                        </span>
                        <span>
                          <b>{dinero(v.precio_venta)}</b> · <span className={`etiqueta-estado ${estado.clase}`}>{estado.texto}</span> {v.stock}{' '}
                          {v.stock === 1 ? 'disponible' : 'disponibles'}
                          {enCarrito.has(v.id) && <> · En el carrito: {enCarrito.get(v.id) ?? '?'}</>}
                        </span>
                      </div>
                      <button
                        className="btn btn-chico"
                        type="button"
                        disabled={v.stock === 0}
                        aria-label={v.stock === 0 ? `${etiqueta}: sin stock` : `Agregar ${etiqueta}`}
                        onClick={() => agregar(v)}
                      >
                        {v.stock === 0 ? 'Sin stock' : 'Agregar'}
                      </button>
                    </li>
                  )
                })}
              </ul>
              {resultados.total > resultados.items.length && (
                <p className="ayuda">Hay {resultados.total} coincidencias; se muestran las primeras {resultados.items.length}. Escribe más del SKU para acotar.</p>
              )}
            </>
          )}
        </div>

        <div className="tarjeta pos-carrito">
          <h2>Carrito</h2>
          {lineas.length === 0 ? (
            <p className="ayuda">Todavía no agregaste prendas. Busca una por su SKU o nombre.</p>
          ) : (
            <ul className="carrito" aria-label="Prendas del carrito">
              {lineas.map((l) => {
                const nombre = nombrePrenda(l)
                const dato = porLinea.get(l.variante_id)
                const invalida = cantidadValida(l.cantidad) === null
                const problema = invalida ? 'Escribe un entero de 1 o más.' : interpretado?.porVariante[l.variante_id]
                return (
                  <li key={l.variante_id} className="linea-carrito">
                    <div className="ficha">
                      <Prenda categoria={l.categoria} color={l.color} />
                    </div>
                    <div className="linea-info">
                      <strong>{l.producto}</strong>
                      <span>
                        Talla {l.talla} · {l.color} · <span className="sku">{l.sku}</span>
                      </span>
                    </div>
                    <div className="linea-cantidad">
                      <div className="cantidad" role="group" aria-label={`Cantidad de ${nombre}`}>
                        <button type="button" className="btn btn-sec btn-chico" aria-label={`Quitar una unidad de ${nombre}`} disabled={enviando} onClick={() => sumar(l.variante_id, -1)}>
                          −
                        </button>
                        <input
                          type="text"
                          inputMode="numeric"
                          autoComplete="off"
                          aria-label={`Unidades de ${nombre}`}
                          aria-invalid={problema ? 'true' : undefined}
                          aria-describedby={problema ? `cant-${l.variante_id}-error` : undefined}
                          value={l.cantidad}
                          disabled={enviando}
                          onChange={(e) => poner(l.variante_id, e.target.value)}
                        />
                        <button type="button" className="btn btn-sec btn-chico" aria-label={`Agregar una unidad de ${nombre}`} disabled={enviando} onClick={() => sumar(l.variante_id, 1)}>
                          +
                        </button>
                      </div>
                      {problema && (
                        <span className="error-campo" id={`cant-${l.variante_id}-error`}>
                          Error: {problema}
                        </span>
                      )}
                    </div>
                    <div className="linea-importe">
                      {dato ? (
                        <>
                          <b>{dinero(dato.importe_neto)}</b>
                          <small>{dinero(dato.precio_unitario)} c/u</small>
                        </>
                      ) : (
                        <small>{calculando ? 'Calculando…' : '—'}</small>
                      )}
                    </div>
                    {dato && (dato.promocion || dato.descuento_limitado) && (
                      <div className="linea-chips">
                        {dato.promocion && (
                          <span className="etiqueta-estado ok">
                            {dato.promocion.nombre}: −{dinero(dato.descuento_monto)}
                          </span>
                        )}
                        {dato.descuento_limitado && <span className="etiqueta-estado bajo">Descuento limitado al costo</span>}
                      </div>
                    )}
                    <button type="button" className="boton-enlace linea-quitar" aria-label={`Quitar ${nombre} del carrito`} disabled={enviando} onClick={() => quitar(l.variante_id, nombre)}>
                      Quitar
                    </button>
                  </li>
                )
              })}
            </ul>
          )}

          {interpretado && !calculoReintentable && (
            <Aviso key={rechazoVigente?.id ?? 'calculo'} tipo="error" titulo={interpretado.titulo} enfocar={Boolean(rechazoVigente)}>
              <span>{interpretado.frases.length > 0 ? interpretado.mensaje : errorVigente.mensaje}</span>
              {interpretado.frases.length > 0 && (
                <ul>
                  {interpretado.frases.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>
              )}
              {rechazoResuelto && <p>Ya se actualizaron los totales con el stock de ahora. Revisa el carrito y confirma de nuevo.</p>}
              {interpretado.quitables.length > 0 && (
                <div className="botones">
                  <button
                    className="btn btn-sec btn-chico"
                    type="button"
                    disabled={enviando}
                    onClick={() => setLineas((ls) => ls.filter((l) => !interpretado.quitables.includes(l.variante_id)))}
                  >
                    Quitar estas prendas del carrito
                  </button>
                </div>
              )}
            </Aviso>
          )}
          {calculoReintentable && (
            <Aviso
              tipo="error"
              titulo="No se pudieron calcular los totales"
              acciones={
                <button className="btn" type="button" onClick={() => setIntento((n) => n + 1)}>
                  Reintentar
                </button>
              }
            >
              {actual.error.mensaje} Tu carrito se conserva.
            </Aviso>
          )}
          {pendiente && !enviando && <RevisarVentas alVaciar={vaciar} alReintentar={() => { setPendiente(false); setRechazo(null) }} />}

          {lineas.length > 0 && (
            <>
              <Campo id="pos-notas" etiqueta="Nota de la venta (opcional)">
                {(p) => <input {...p} type="text" maxLength={2000} autoComplete="off" value={notas} disabled={enviando} onChange={(e) => setNotas(e.target.value)} />}
              </Campo>
              <div className="pos-pie">
                {totales ? (
                  <TotalesVenta venta={totales} />
                ) : (
                  <p className="ayuda" role="status">
                    {calculando ? 'Calculando totales…' : todasValidas ? 'Los totales aparecen cuando el sistema los calcula.' : 'Corrige las cantidades para ver los totales.'}
                  </p>
                )}
                <div className="botones">
                  <button className="btn" type="button" disabled={!puedeConfirmar} onClick={confirmar}>
                    {enviando ? 'Registrando la venta…' : 'Confirmar venta'}
                  </button>
                  <button className="btn btn-sec" type="button" disabled={enviando} onClick={vaciar}>
                    Vaciar carrito
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
