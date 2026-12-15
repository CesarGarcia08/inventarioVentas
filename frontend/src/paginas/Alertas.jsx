import { Link, useSearchParams } from 'react-router-dom'
import { alertas } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Prenda from '../componentes/Prenda.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { fechaHora } from '../utilidades/formato.js'
import { leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20

// "Enviada" solo quiere decir que n8n aceptó el aviso; no que el correo llegó.
const ENVIOS = {
  pendiente: { clase: 'bajo', texto: 'Envío pendiente', nota: 'En curso o interrumpido.' },
  enviada: { clase: 'vigente', texto: 'Enviada a n8n', nota: null },
  fallida: { clase: 'agotado', texto: 'Envío fallido', nota: null },
}

function Envio({ alerta }) {
  const envio = ENVIOS[alerta.estado_envio] ?? { clase: 'ok', texto: `Envío: ${String(alerta.estado_envio)}`, nota: null }
  return (
    <>
      <span className={`etiqueta-estado ${envio.clase}`}>{envio.texto}</span>
      {alerta.estado_envio === 'fallida' && alerta.error_envio && <small className="nota-celda">{alerta.error_envio}</small>}
      {envio.nota && <small className="nota-celda">{envio.nota}</small>}
    </>
  )
}

export default function Alertas() {
  const [parametros] = useSearchParams()
  const todas = parametros.get('estado') === 'todas'
  const pagina = leerPagina(parametros)
  useTitulo('Alertas de stock')
  const lista = useCargar(
    () => alertas.listar({ estado: todas ? 'todas' : 'abiertas', pagina, tamano: TAMANO }),
    `${todas}|${pagina}`,
  )

  return (
    <section className="pantalla" aria-labelledby="t-alertas">
      <div className="cabecera">
        <h1 id="t-alertas">Alertas de stock</h1>
      </div>
      <div className="tabla-cab">
        <nav className="pestanas" aria-label="Ver alertas">
          <Link to={{ search: '' }} aria-current={!todas ? 'true' : undefined}>
            Abiertas
          </Link>
          <Link to={{ search: '?estado=todas' }} aria-current={todas ? 'true' : undefined}>
            Todas
          </Link>
        </nav>
        <p className="ayuda explica">
          Se emite una alerta cuando una variante llega a su stock mínimo. Se cierra sola cuando el stock vuelve a subir por encima del mínimo.
        </p>
      </div>
      <Aviso tipo="info">
        <strong className="en-linea">Sobre el envío.</strong> «Enviada a n8n» significa que n8n aceptó el aviso; no garantiza que el correo haya llegado (eso se revisa en n8n). Las alertas con envío fallido no se reenvían desde aquí.
      </Aviso>
      {lista.cargando && <Cargando texto="Cargando alertas…" columnas={7} />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="alertas" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={todas ? 'Todavía no hay alertas' : 'No hay alertas abiertas'}
          texto={
            todas
              ? 'Aparecerán cuando una variante llegue a su stock mínimo.'
              : 'Todas las variantes están por encima de su stock mínimo, o sus alertas ya se cerraron.'
          }
        >
          {!todas && (
            <Link className="btn btn-sec" to={{ search: '?estado=todas' }}>
              Ver también las cerradas
            </Link>
          )}
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Alertas de stock" compacta>
            <caption>
              {todas ? 'Todas las alertas' : 'Alertas abiertas'} <span className="ayuda">La más reciente primero</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">Producto</th>
                <th scope="col">SKU</th>
                <th scope="col">Talla</th>
                <th scope="col">Color</th>
                <th scope="col" className="num">Stock al emitir</th>
                <th scope="col" className="num">Stock mínimo</th>
                <th scope="col">Emitida</th>
                <th scope="col">Estado de la alerta</th>
                <th scope="col">Envío del aviso</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.items.map((a) => (
                <tr key={a.id}>
                  <th scope="row" className="libre celda-producto">
                    <div className="alerta-prod">
                      <span className="ficha">
                        <Prenda nombre={a.producto} color={a.color} />
                      </span>
                      <span>{a.producto}</span>
                    </div>
                  </th>
                  <td className="sku">{a.sku}</td>
                  <td>{a.talla}</td>
                  <td>{a.color}</td>
                  <td className="num">{a.stock_al_emitir}</td>
                  <td className="num">{a.stock_minimo}</td>
                  <td className="emitida">{fechaHora(a.emitida_en)}</td>
                  <td>
                    {a.repuesta_en ? (
                      <>
                        <span className="etiqueta-estado ok">Repuesta</span>
                        <small className="nota-celda">{fechaHora(a.repuesta_en)}</small>
                      </>
                    ) : (
                      <span className="etiqueta-estado bajo">Abierta</span>
                    )}
                  </td>
                  <td className="libre">
                    <Envio alerta={a} />
                  </td>
                </tr>
              ))}
            </tbody>
          </Tabla>
          <p className="ayuda">«Stock al emitir» es el stock que había cuando se emitió la alerta, no el de ahora.</p>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="alerta" plural="alertas" />
        </>
      )}
    </section>
  )
}
