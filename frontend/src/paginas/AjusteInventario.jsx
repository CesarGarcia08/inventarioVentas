import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { inventario, variantes } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import { aEntero, camposDeError } from '../utilidades/errores.js'
import { cargarTodas, nombreVariante, TOPE_LISTAS, useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

const TIPOS = [
  ['dano', 'Prenda dañada (resta unidades)'],
  ['extravio', 'Prenda extraviada (resta unidades)'],
  ['conteo', 'Conteo físico (informas cuántas hay)'],
]

function Formulario({ vars, inicial, incompleta, total }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const [valores, setValores] = useState({ variante_id: inicial, tipo: 'dano', cantidad: '', stock_contado: '', motivo: '' })
  const [locales, setLocales] = useState(null)
  const [refrescadas, setRefrescadas] = useState({})
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)
  const poner = (campo) => (e) => setValores((v) => ({ ...v, [campo]: e.target.value }))
  const variante = refrescadas[valores.variante_id] ?? vars.find((v) => String(v.id) === valores.variante_id)

  // Si la API dice que no hay stock suficiente, el stock que se muestra puede estar viejo: se vuelve a pedir.
  useEffect(() => {
    if (error?.codigo !== 'STOCK_INSUFICIENTE') return
    const id = valores.variante_id
    variantes.obtener(id).then((actual) => setRefrescadas((r) => ({ ...r, [id]: actual }))).catch(() => {})
    // Solo debe repetirse cuando llega un error nuevo, no cada vez que cambia el formulario.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [error])
  const esConteo = valores.tipo === 'conteo'

  async function guardar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!valores.variante_id) faltan.variante_id = 'Elige una variante.'
    const numero = aEntero(esConteo ? valores.stock_contado : valores.cantidad)
    const campoNumero = esConteo ? 'stock_contado' : 'cantidad'
    if (numero === null || (!esConteo && numero < 1)) {
      faltan[campoNumero] = esConteo ? 'Escribe un entero de 0 o más.' : 'Escribe un entero de 1 o más.'
    }
    if (!valores.motivo.trim()) faltan.motivo = 'Escribe el motivo del ajuste.'
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = {
      variante_id: Number(valores.variante_id),
      tipo: valores.tipo,
      motivo: valores.motivo.trim(),
      [campoNumero]: numero,
    }
    const hecho = await enviar(() => inventario.ajustar(cuerpo))
    if (hecho) {
      navegar(`/inventario/movimientos?variante_id=${cuerpo.variante_id}`, {
        state: { aviso: `Ajuste guardado. El stock de ${hecho.movimiento.sku} ahora es ${hecho.stock}.` },
      })
    }
  }

  const campos = { ...camposDeError(error, { SIN_DIFERENCIA: 'stock_contado' }), ...locales }
  return (
    <section className="pantalla" aria-labelledby="t-aj">
      <div className="cabecera">
        <h1 id="t-aj">Ajustar inventario</h1>
      </div>
      <p className="ayuda">
        Usa esta pantalla cuando una prenda se dañó o se perdió, o cuando el conteo físico no coincide. Cada ajuste queda en los movimientos con tu nombre y el motivo.
      </p>
      {incompleta && (
        <Aviso tipo="info">
          La lista de variantes muestra solo las primeras {TOPE_LISTAS} de {total}.
        </Aviso>
      )}
      <AvisoError error={error} titulo="No se guardó el ajuste" camposMostrados={['variante_id', 'cantidad', 'stock_contado', 'motivo']} />
      <form className="formulario tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <Campo
          id="a-var"
          etiqueta="Variante"
          requerido
          error={campos.variante_id}
          ayuda={variante ? <>Stock actual de {variante.sku}: <strong>{variante.stock} {variante.stock === 1 ? 'unidad' : 'unidades'}</strong>.</> : undefined}
        >
          {(p) => (
            <select {...p} value={valores.variante_id} onChange={poner('variante_id')}>
              <option value="">Elige una variante</option>
              {vars.map((v) => (
                <option key={v.id} value={v.id}>
                  {nombreVariante(v)}
                </option>
              ))}
            </select>
          )}
        </Campo>
        <fieldset className="campo">
          <legend>Tipo de ajuste</legend>
          <div className="opciones">
            {TIPOS.map(([valor, texto]) => (
              <label key={valor}>
                <input type="radio" name="a-tipo" value={valor} checked={valores.tipo === valor} onChange={poner('tipo')} /> {texto}
              </label>
            ))}
          </div>
        </fieldset>
        {esConteo ? (
          <Campo id="a-cont" etiqueta="Stock contado en la tienda" requerido error={campos.stock_contado}>
            {(p) => <input {...p} type="number" min="0" step="1" style={{ maxWidth: '10rem' }} value={valores.stock_contado} onChange={poner('stock_contado')} />}
          </Campo>
        ) : (
          <Campo id="a-cant" etiqueta="Cantidad que sale del inventario" requerido error={campos.cantidad}>
            {(p) => <input {...p} type="number" min="1" step="1" style={{ maxWidth: '10rem' }} value={valores.cantidad} onChange={poner('cantidad')} />}
          </Campo>
        )}
        <Campo id="a-mot" etiqueta="Motivo" requerido error={campos.motivo} ayuda="Obligatorio. Se muestra en el historial de movimientos.">
          {(p) => <textarea {...p} maxLength={200} placeholder="Por ejemplo: Mancha de tinta en la bastilla" value={valores.motivo} onChange={poner('motivo')} />}
        </Campo>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : 'Guardar ajuste'}
          </button>
          <button className="btn btn-sec" type="button" onClick={() => navegar('/inventario/movimientos')}>
            Cancelar
          </button>
        </div>
      </form>
    </section>
  )
}

export default function AjusteInventario() {
  useTitulo('Ajustar inventario')
  const [parametros] = useSearchParams()
  const vars = useCargar(() => cargarTodas(variantes.listar), 'variantes')
  if (vars.cargando) return <Cargando texto="Cargando variantes…" filas={3} columnas={2} />
  if (vars.error) return <ErrorCarga error={vars.error} alReintentar={vars.recargar} />
  // Una variante pedida en la dirección que no existe en la lista se ignora (no se envía nada raro).
  const pedida = parametros.get('variante') ?? ''
  const variantePedida = vars.datos.items.some((v) => String(v.id) === pedida) ? pedida : ''
  return <Formulario vars={vars.datos.items} incompleta={vars.datos.incompleta} total={vars.datos.total} inicial={variantePedida} />
}
