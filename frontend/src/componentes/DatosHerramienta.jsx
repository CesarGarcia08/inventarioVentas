import { Component } from 'react'
import { Aviso } from './Aviso.jsx'
import Tabla from './Tabla.jsx'
import { dinero, fechaDia } from '../utilidades/formato.js'

// Los datos que devolvió una herramienta del asistente, en tablas y no como JSON. Todo lo que llega es texto no confiable:
// se pinta como texto de React y cualquier forma inesperada se muestra con lo que se pueda, sin romper la pantalla.
const esObjeto = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const filas = (v) => (Array.isArray(v) ? v.filter(esObjeto) : [])
const texto = (v) => {
  if (typeof v === 'string' || typeof v === 'number') return String(v)
  if (typeof v === 'boolean') return v ? 'Sí' : 'No'
  return '—'
}
const importe = (v) => (typeof v === 'string' || typeof v === 'number' ? dinero(String(v)) : '—')
const dia = (v) => (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) ? fechaDia(v) : texto(v))
const hayNumero = (v) => typeof v === 'number' && Number.isFinite(v)

export const TITULOS = {
  consultar_stock: 'Consulta de stock',
  stock_bajo: 'Variantes con stock bajo',
  ventas_por_periodo: 'Ventas por período',
  mas_vendidos: 'Más vendidos',
  valor_inventario: 'Valor del inventario',
}

const ETIQUETAS_ARGUMENTO = {
  categoria: 'Categoría',
  agrupar_por: 'Agrupado por',
  limite: 'Límite',
  sku: 'SKU',
  producto: 'Producto',
  talla: 'Talla',
  color: 'Color',
}

export function Argumentos({ argumentos }) {
  if (!esObjeto(argumentos)) return null
  const { desde, hasta, ...resto } = argumentos
  const partes = []
  if (desde !== undefined || hasta !== undefined) partes.push(['Período', `${dia(desde)} al ${dia(hasta)}`])
  for (const [clave, valor] of Object.entries(resto)) partes.push([ETIQUETAS_ARGUMENTO[clave] ?? clave, texto(valor)])
  return (
    <p className="argumentos">
      <span className="ayuda">Se consultó con:</span>{' '}
      {partes.length === 0
        ? 'sin filtros'
        : partes.map(([nombre, valor], i) => (
            <span key={`${nombre}-${i}`} className="argumento">
              {nombre}: <strong>{valor}</strong>
            </span>
          ))}
    </p>
  )
}

function Recorte({ resultado, mostradosTotal }) {
  const porTamano = resultado.recortado_por_tamano === true
  const truncado = resultado.truncado === true
  if (!porTamano && !truncado) return null
  return (
    <Aviso tipo="info" titulo="Resultado recortado">
      {porTamano
        ? 'El resultado era demasiado grande y se acortó: la lista está incompleta. No sumes las filas; usa los totales, si los hay.'
        : 'Hay más filas de las que se muestran.'}
      {mostradosTotal && ` Se muestran ${mostradosTotal}.`}
    </Aviso>
  )
}

function Stock({ resultado, nombre }) {
  const items = filas(resultado.items)
  const mostradosTotal = hayNumero(resultado.mostrados) && hayNumero(resultado.total) ? `${resultado.mostrados} de ${resultado.total} variantes${hayNumero(resultado.unidades) ? `, ${resultado.unidades} unidades en total` : ''}` : null
  return (
    <>
      <Recorte resultado={resultado} mostradosTotal={mostradosTotal} />
      {items.length === 0 ? (
        <p className="ayuda">No hay variantes en este resultado.</p>
      ) : (
        <Tabla etiqueta={TITULOS[nombre]} compacta>
          <caption>
            {TITULOS[nombre]} {mostradosTotal && !resultado.truncado && !resultado.recortado_por_tamano && <span className="ayuda">{mostradosTotal}</span>}
          </caption>
          <thead>
            <tr>
              <th scope="col">SKU</th>
              <th scope="col">Producto</th>
              <th scope="col">Categoría</th>
              <th scope="col">Talla</th>
              <th scope="col">Color</th>
              <th scope="col" className="num">Stock</th>
              <th scope="col" className="num">Mínimo</th>
              <th scope="col">Situación</th>
            </tr>
          </thead>
          <tbody>
            {items.map((v, i) => (
              <tr key={`${texto(v.variante_id)}-${i}`}>
                <td className="sku">{texto(v.sku)}</td>
                <th scope="row" className="libre">{texto(v.producto)}</th>
                <td>{texto(v.categoria)}</td>
                <td>{texto(v.talla)}</td>
                <td>{texto(v.color)}</td>
                <td className="num">{texto(v.stock)}</td>
                <td className="num">{texto(v.stock_minimo)}</td>
                <td>
                  {v.producto_activo === false && <span className="etiqueta-estado ok">Producto inactivo</span>}
                  {v.stock === 0 ? (
                    <span className="etiqueta-estado agotado">Agotado</span>
                  ) : v.stock_bajo === true ? (
                    <span className="etiqueta-estado bajo">Stock bajo</span>
                  ) : (
                    v.producto_activo !== false && <span className="etiqueta-estado ok">Stock suficiente</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </Tabla>
      )}
    </>
  )
}

function Ventas({ resultado }) {
  const dias = filas(resultado.dias)
  const totales = esObjeto(resultado.totales) ? resultado.totales : null
  const omitidos = hayNumero(resultado.dias_sin_movimiento) ? resultado.dias_sin_movimiento : 0
  return (
    <>
      <Recorte resultado={resultado} />
      {totales && (
        <dl className="cifras" aria-label="Totales del período">
          <div>
            <dt>Ventas</dt>
            <dd>{importe(totales.ventas_total)}</dd>
          </div>
          <div>
            <dt>Devoluciones</dt>
            <dd>{importe(totales.devoluciones_total)}</dd>
          </div>
          <div>
            <dt>Neto</dt>
            <dd>{importe(totales.neto)}</dd>
          </div>
          <div>
            <dt>Número de ventas</dt>
            <dd>{texto(totales.num_ventas)}</dd>
          </div>
        </dl>
      )}
      {dias.length > 0 && (
        <Tabla etiqueta="Ventas por día" compacta>
          <caption>Días con movimiento</caption>
          <thead>
            <tr>
              <th scope="col">Fecha</th>
              <th scope="col" className="num">Ventas</th>
              <th scope="col" className="num">Devoluciones</th>
              <th scope="col" className="num">Neto</th>
              <th scope="col" className="num">N.º de ventas</th>
            </tr>
          </thead>
          <tbody>
            {dias.map((d, i) => (
              <tr key={`${texto(d.fecha)}-${i}`}>
                <th scope="row">{dia(d.fecha)}</th>
                <td className="num">{importe(d.ventas_total)}</td>
                <td className="num">{importe(d.devoluciones_total)}</td>
                <td className="num">{importe(d.neto)}</td>
                <td className="num">{texto(d.num_ventas)}</td>
              </tr>
            ))}
          </tbody>
        </Tabla>
      )}
      {omitidos > 0 && <p className="ayuda">Se omitieron {omitidos} {omitidos === 1 ? 'día' : 'días'} sin ventas ni devoluciones; los totales los incluyen.</p>}
      {dias.length === 0 && !totales && <p className="ayuda">No hay días en este resultado.</p>}
    </>
  )
}

function MasVendidos({ resultado }) {
  const items = filas(resultado.items)
  const porProducto = resultado.agrupar_por === 'producto' || items.some((i) => 'producto_id' in i)
  return (
    <>
      <Recorte resultado={resultado} />
      {items.length === 0 ? (
        <p className="ayuda">Nada vendido en este período.</p>
      ) : (
        <Tabla etiqueta="Más vendidos" compacta>
          <caption>{porProducto ? 'Más vendidos por producto' : 'Más vendidos por talla'}</caption>
          <thead>
            <tr>
              <th scope="col" className="num">Puesto</th>
              <th scope="col">{porProducto ? 'Producto' : 'Talla'}</th>
              {porProducto && <th scope="col" className="num">Producto n.º</th>}
              <th scope="col" className="num">Unidades netas</th>
            </tr>
          </thead>
          <tbody>
            {items.map((i, n) => (
              <tr key={`${texto(i.producto_id)}-${texto(i.clave)}-${n}`}>
                <td className="num">{n + 1}</td>
                <th scope="row" className="libre">{texto(i.clave)}</th>
                {porProducto && <td className="num">{texto(i.producto_id)}</td>}
                <td className="num">{texto(i.unidades)}</td>
              </tr>
            ))}
          </tbody>
        </Tabla>
      )}
    </>
  )
}

function Inventario({ resultado }) {
  return (
    <dl className="cifras" aria-label="Cifras del inventario">
      <div>
        <dt>Valor a precio de costo</dt>
        <dd>{importe(resultado.valor_costo)}</dd>
      </div>
      <div>
        <dt>Valor a precio de venta</dt>
        <dd>{importe(resultado.valor_venta)}</dd>
      </div>
      <div>
        <dt>Unidades en stock</dt>
        <dd>{texto(resultado.unidades)}</dd>
      </div>
      <div>
        <dt>Variantes</dt>
        <dd>{texto(resultado.variantes)}</dd>
      </div>
    </dl>
  )
}

// Forma que la pantalla no reconoce: se muestran solo los valores simples, nunca JSON crudo.
function Generico({ resultado }) {
  if (!esObjeto(resultado)) {
    return typeof resultado === 'string' ? <p className="texto-plano">{resultado}</p> : <p className="ayuda">Este resultado no se puede mostrar en una tabla.</p>
  }
  const simples = Object.entries(resultado).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v))
  return (
    <>
      <Recorte resultado={resultado} />
      <p className="ayuda">La pantalla no reconoce la forma de este resultado; se muestran solo sus valores simples.</p>
      {simples.length > 0 && (
        <dl className="lista-datos">
          {simples.map(([clave, valor]) => (
            <div key={clave} className="dato-simple">
              <dt>{clave}</dt>
              <dd>{texto(valor)}</dd>
            </div>
          ))}
        </dl>
      )}
    </>
  )
}

function Cuerpo({ nombre, resultado }) {
  if (esObjeto(resultado) && typeof resultado.error === 'string') {
    return (
      <>
        <Recorte resultado={resultado} />
        <p className="texto-plano">{resultado.error}</p>
      </>
    )
  }
  if (!esObjeto(resultado)) return <Generico resultado={resultado} />
  if ((nombre === 'consultar_stock' || nombre === 'stock_bajo') && Array.isArray(resultado.items)) return <Stock resultado={resultado} nombre={nombre} />
  if (nombre === 'ventas_por_periodo' && (Array.isArray(resultado.dias) || esObjeto(resultado.totales))) return <Ventas resultado={resultado} />
  if (nombre === 'mas_vendidos' && Array.isArray(resultado.items)) return <MasVendidos resultado={resultado} />
  if (nombre === 'valor_inventario' && 'valor_costo' in resultado) return <Inventario resultado={resultado} />
  return <Generico resultado={resultado} />
}

// Un dato mal formado no debe tumbar la respuesta entera ni el resto de la pantalla.
class LimiteDato extends Component {
  state = { fallo: false }
  static getDerivedStateFromError() {
    return { fallo: true }
  }
  componentDidCatch(error) {
    console.error('No se pudo mostrar un dato del asistente:', error)
  }
  render() {
    if (this.state.fallo) return <Aviso tipo="info">No se pudo mostrar este dato.</Aviso>
    return this.props.children
  }
}

export default function DatosHerramienta({ herramienta }) {
  const nombre = typeof herramienta?.nombre === 'string' ? herramienta.nombre : 'desconocida'
  return (
    <div className="dato-herramienta">
      <h4>{TITULOS[nombre] ?? `Herramienta ${nombre}`}</h4>
      <LimiteDato>
        <Argumentos argumentos={herramienta?.argumentos} />
        <Cuerpo nombre={nombre} resultado={herramienta?.resultado} />
      </LimiteDato>
    </div>
  )
}
