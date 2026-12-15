import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { devoluciones, ventas } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { devolucionPendiente, marcarDevolucionPendiente } from '../utilidades/borradores.js'
import { aEntero, camposDeError, comoErrorApi, esIncierto } from '../utilidades/errores.js'
import { dinero, fechaHora } from '../utilidades/formato.js'
import { useCargar, useEnfocarError, useTitulo } from '../utilidades/hooks.js'
import { interpretarExcesoDevolucion, nombrePrenda } from '../utilidades/ventas.js'

// Si se corta la conexión al registrar, la devolución pudo guardarse: se enseñan las de esta venta para comprobarlo.
function RevisarDevoluciones({ ventaId, alReintentar, alVerVenta }) {
  const lista = useCargar(() => devoluciones.listar({ venta_id: ventaId, tamano: 5 }), ventaId)
  return (
    <Aviso
      tipo="error"
      titulo="No sabemos si la devolución se guardó"
      enfocar
      acciones={
        <>
          <Link className="btn btn-sec" to={`/ventas/${ventaId}`} onClick={alVerVenta}>
            Sí aparece: ver la venta
          </Link>
          <button className="btn" type="button" onClick={alReintentar}>
            No aparece: intentar de nuevo
          </button>
        </>
      }
    >
      <p>Se cortó la conexión justo al registrar. Antes de repetirla, revisa si ya aparece entre las devoluciones de esta venta.</p>
      {lista.cargando && <p role="status">Buscando las devoluciones de la venta…</p>}
      {lista.error && <p>No se pudo consultar la lista ({lista.error.mensaje}). Revisa la venta cuando vuelva la conexión.</p>}
      {lista.datos && lista.datos.items.length === 0 && <p>Esta venta todavía no tiene devoluciones registradas.</p>}
      {lista.datos && lista.datos.items.length > 0 && (
        <ul aria-label="Devoluciones de la venta">
          {lista.datos.items.map((d) => (
            <li key={d.id}>
              Devolución #{d.id}, {fechaHora(d.fecha)}: {d.motivo} ({dinero(d.monto_reembolso)})
            </li>
          ))}
        </ul>
      )}
    </Aviso>
  )
}

function Formulario({ venta, alActualizar, motivo, setMotivo }) {
  const navegar = useNavigate()
  const { usuario } = useSesion()
  const [cantidades, setCantidades] = useState(() => Object.fromEntries(venta.articulos.map((a) => [a.id, ''])))
  const [buenEstado, setBuenEstado] = useState(false)
  const [locales, setLocales] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState(null)
  // Hay una devolución enviada sin respuesta definitiva (también tras recargar): hay que revisar antes de repetirla.
  const [pendiente, setPendiente] = useState(() => devolucionPendiente(usuario.id, venta.id))
  const bloqueo = useRef(false)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)

  const porDevolver = (a) => a.cantidad - a.cantidad_devuelta

  async function guardar(evento) {
    evento.preventDefault()
    if (bloqueo.current || pendiente) return
    const faltan = {}
    const articulos = []
    for (const a of venta.articulos) {
      const texto = (cantidades[a.id] ?? '').trim()
      if (!texto || texto === '0') continue
      const n = aEntero(texto)
      if (n === null) faltan[`cant-${a.id}`] = 'Escribe un entero.'
      else if (n === 0) continue // "00" es lo mismo que no devolver esa prenda
      else if (n > porDevolver(a)) faltan[`cant-${a.id}`] = `Solo quedan ${porDevolver(a)} por devolver.`
      else articulos.push({ detalle_venta_id: a.id, cantidad: n })
    }
    if (Object.keys(faltan).length === 0 && articulos.length === 0) faltan.articulos = 'Escribe cuántas unidades devuelve el cliente en al menos una prenda.'
    if (!motivo.trim()) faltan.motivo = 'Escribe el motivo de la devolución.'
    if (!buenEstado) faltan.prendas_en_buen_estado = 'Confirma que revisaste las prendas y están en buen estado.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return

    bloqueo.current = true
    setEnviando(true)
    setError(null)
    // Se anota ANTES de enviar: si la página se recarga o la respuesta no llega, la devolución pudo guardarse.
    marcarDevolucionPendiente(usuario.id, venta.id, true)
    setPendiente(true)
    try {
      const hecha = await devoluciones.crear({ venta_id: venta.id, motivo: motivo.trim(), prendas_en_buen_estado: true, articulos })
      marcarDevolucionPendiente(usuario.id, venta.id, false)
      navegar(`/devoluciones/${hecha.id}`, { state: { registrada: true } })
    } catch (fallo) {
      const e = comoErrorApi(fallo)
      if (esIncierto(e)) return // sigue pendiente: ni red ni 5xx dicen si se guardó
      marcarDevolucionPendiente(usuario.id, venta.id, false) // respuesta definitiva (4xx): no se guardó
      setPendiente(false)
      setError(e)
    } finally {
      bloqueo.current = false
      setEnviando(false)
    }
  }

  const campos = { ...camposDeError(error), ...locales }
  const frasesExceso = error?.codigo === 'DEVOLUCION_EXCEDE_VENDIDO' ? interpretarExcesoDevolucion(error, venta.articulos) : []
  const mostrados = Object.keys(campos)
  const hayAvisoGeneral = error && frasesExceso.length === 0

  return (
    <form className="tarjeta" onSubmit={guardar} noValidate ref={formulario}>
      {frasesExceso.length > 0 && (
        <Aviso
          key={error.mensaje + frasesExceso.join()}
          tipo="error"
          titulo="Esas cantidades superan lo vendido"
          enfocar
          acciones={
            <button className="btn btn-sec" type="button" onClick={alActualizar}>
              Actualizar cantidades de la venta
            </button>
          }
        >
          <ul>
            {frasesExceso.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </Aviso>
      )}
      {hayAvisoGeneral && <AvisoError error={error} titulo="No se registró la devolución" camposMostrados={mostrados} />}
      {pendiente && !enviando && (
        <RevisarDevoluciones
          ventaId={venta.id}
          alVerVenta={() => marcarDevolucionPendiente(usuario.id, venta.id, false)}
          alReintentar={() => {
            marcarDevolucionPendiente(usuario.id, venta.id, false)
            setPendiente(false)
            setError(null)
          }}
        />
      )}
      {campos.articulos && (
        <p className="error-campo" role="alert" id="dev-articulos-error">
          Error: {campos.articulos}
        </p>
      )}
      <Tabla etiqueta="Prendas de la venta que se pueden devolver">
        <caption>Prendas de la venta</caption>
        <thead>
          <tr>
            <th scope="col">Prenda</th>
            <th scope="col" className="num">Vendidas</th>
            <th scope="col" className="num">Ya devueltas</th>
            <th scope="col" className="num">Por devolver</th>
            <th scope="col">Devolver ahora</th>
          </tr>
        </thead>
        <tbody>
          {venta.articulos.map((a) => {
            const primeraEditable = venta.articulos.find((x) => porDevolver(x) > 0)?.id === a.id
            const nombre = nombrePrenda(a)
            const queda = porDevolver(a)
            const problema = campos[`cant-${a.id}`]
            // Si falta indicar cantidades, el foco va a la primera prenda que se puede devolver y el aviso se anuncia.
            const sinCantidades = Boolean(campos.articulos) && primeraEditable
            return (
              <tr key={a.id}>
                <th scope="row" className="libre">
                  {a.producto}
                  <small className="ayuda" style={{ display: 'block', fontWeight: 400 }}>
                    Talla {a.talla} · {a.color} · <span className="sku">{a.sku}</span>
                  </small>
                </th>
                <td className="num">{a.cantidad}</td>
                <td className="num">{a.cantidad_devuelta}</td>
                <td className="num">{queda}</td>
                <td>
                  {queda > 0 ? (
                    <>
                      <input
                        type="text"
                        inputMode="numeric"
                        autoComplete="off"
                        placeholder="0"
                        aria-label={`Unidades a devolver de ${nombre} (${a.sku})`}
                        aria-invalid={problema || sinCantidades ? 'true' : undefined}
                        aria-describedby={problema ? `cant-${a.id}-error` : sinCantidades ? 'dev-articulos-error' : undefined}
                        value={cantidades[a.id]}
                        disabled={enviando}
                        onChange={(e) => setCantidades((c) => ({ ...c, [a.id]: e.target.value }))}
                      />
                      {problema && (
                        <span className="error-campo" id={`cant-${a.id}-error`}>
                          Error: {problema}
                        </span>
                      )}
                    </>
                  ) : (
                    <span className="ayuda">Ya se devolvió completa</span>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </Tabla>
      <Campo id="dev-motivo" etiqueta="Motivo" requerido error={campos.motivo} ayuda="Hasta 150 caracteres. Queda en el movimiento de inventario.">
        {(p) => <input {...p} type="text" maxLength={150} autoComplete="off" value={motivo} disabled={enviando} onChange={(e) => setMotivo(e.target.value)} />}
      </Campo>
      <div className="campo">
        <div className="opciones">
          <label htmlFor="dev-estado">
            <input
              id="dev-estado"
              type="checkbox"
              checked={buenEstado}
              disabled={enviando}
              aria-invalid={campos.prendas_en_buen_estado ? 'true' : undefined}
              aria-describedby={campos.prendas_en_buen_estado ? 'dev-estado-error' : undefined}
              onChange={(e) => setBuenEstado(e.target.checked)}
            />
            Revisé las prendas y están en buen estado
          </label>
        </div>
        {campos.prendas_en_buen_estado && (
          <span className="error-campo" id="dev-estado-error">
            Error: {campos.prendas_en_buen_estado}
          </span>
        )}
        <span className="ayuda">Solo se aceptan prendas en buen estado: una prenda dañada no se devuelve ni se reembolsa.</span>
      </div>
      <p className="ayuda">El reembolso lo calcula el sistema al registrar la devolución, con los precios y descuentos de la venta original.</p>
      <div className="botones">
        <button className="btn" type="submit" disabled={enviando || pendiente}>
          {enviando ? 'Registrando…' : 'Registrar devolución'}
        </button>
        <Link className="btn btn-sec" to={`/ventas/${venta.id}`}>
          Cancelar
        </Link>
      </div>
    </form>
  )
}

export default function DevolucionNueva() {
  const { id } = useParams()
  // El motivo vive aquí para que "Actualizar cantidades" (que vuelve a cargar la venta) no lo borre.
  const [motivo, setMotivo] = useState('')
  useTitulo(`Devolver de la venta #${id}`)
  const venta = useCargar(() => ventas.obtener(id), id)

  if (venta.cargando) return <Cargando texto="Cargando la venta…" filas={4} />
  if (venta.error) return <ErrorCarga error={venta.error} alReintentar={venta.recargar} />
  const v = venta.datos
  const hayPendientes = v.articulos.some((a) => a.cantidad - a.cantidad_devuelta > 0)

  return (
    <section className="pantalla" aria-labelledby="t-dn">
      <Encabezado id="t-dn" titulo={<>Devolución de la venta #{v.id}</>} migas={<><Link to="/ventas">Ventas</Link> / <Link to={`/ventas/${v.id}`}>Venta #{v.id}</Link> / Devolución</>} />
      {hayPendientes ? (
        <Formulario key={v.articulos.map((a) => a.cantidad_devuelta).join('-')} venta={v} alActualizar={venta.recargar} motivo={motivo} setMotivo={setMotivo} />
      ) : (
        <Aviso tipo="info" titulo="Esta venta ya se devolvió completa">
          No quedan prendas por devolver. <Link to={`/ventas/${v.id}`}>Volver a la venta</Link>.
        </Aviso>
      )}
    </section>
  )
}
