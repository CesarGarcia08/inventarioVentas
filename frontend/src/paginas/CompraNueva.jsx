import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { compras, proveedores, variantes } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import Campo from '../componentes/Campo.jsx'
import { Cargando, ErrorCarga } from '../componentes/Estados.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Encabezado from '../componentes/Encabezado.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { borrarBorradorCompra, guardarBorradorCompra, leerBorradorCompra } from '../utilidades/borradores.js'
import { aEntero, camposDeError } from '../utilidades/errores.js'
import { cargarTodas, nombreVariante, TOPE_LISTAS, useCargar, useEnfocarError, useEnvio, useTitulo } from '../utilidades/hooks.js'

let contador = 0
const nuevaFila = () => ({ clave: (contador += 1), variante_id: '', cantidad: '1', costo_unitario: '' })

function Formulario({ provs, vars, variantesIncompletas }) {
  const navegar = useNavigate()
  const { enviando, error, enviar } = useEnvio()
  const { usuario } = useSesion()
  // Si la sesión venció al guardar, se recupera lo que se había escrito (solo de este usuario).
  const [borrador] = useState(() => leerBorradorCompra(usuario.id))
  const [encabezado, setEncabezado] = useState(() => ({ proveedor_id: '', numero_documento: '', notas: '', ...borrador?.encabezado }))
  const [filas, setFilas] = useState(() =>
    borrador?.filas.length
      ? borrador.filas.map((f) => ({ variante_id: '', cantidad: '1', costo_unitario: '', ...f, clave: (contador += 1) }))
      : [nuevaFila()],
  )
  useEffect(() => {
    guardarBorradorCompra(usuario.id, { encabezado, filas })
  }, [usuario.id, encabezado, filas])
  const [locales, setLocales] = useState(null)
  const formulario = useRef(null)
  useEnfocarError(formulario, locales, error)

  const cambiarFila = (clave, cambios) => setFilas((fs) => fs.map((f) => (f.clave === clave ? { ...f, ...cambios } : f)))

  function elegirVariante(clave, id) {
    const variante = vars.find((v) => String(v.id) === id)
    // El costo sugerido es el que ya tiene el catálogo; se puede cambiar.
    cambiarFila(clave, { variante_id: id, ...(variante && 'precio_costo' in variante ? { costo_unitario: variante.precio_costo } : {}) })
  }

  async function guardar(evento) {
    evento.preventDefault()
    const faltan = {}
    if (!encabezado.proveedor_id) faltan.proveedor_id = 'Elige un proveedor.'
    const articulos = []
    filas.forEach((fila, i) => {
      const cantidad = aEntero(fila.cantidad)
      if (!fila.variante_id) faltan[`articulos.${i}.variante_id`] = 'Elige una variante.'
      if (cantidad === null || cantidad < 1) faltan[`articulos.${i}.cantidad`] = 'Escribe un entero de 1 o más.'
      if (!fila.costo_unitario.trim()) faltan[`articulos.${i}.costo_unitario`] = 'Escribe el costo.'
      articulos.push({ variante_id: Number(fila.variante_id), cantidad, costo_unitario: fila.costo_unitario.trim() })
    })
    setLocales(faltan)
    if (Object.keys(faltan).length) return
    const cuerpo = {
      proveedor_id: Number(encabezado.proveedor_id),
      numero_documento: encabezado.numero_documento.trim() || null,
      notas: encabezado.notas.trim() || null,
      articulos,
    }
    const guardada = await enviar(() => compras.crear(cuerpo))
    if (guardada) {
      borrarBorradorCompra(usuario.id)
      navegar(`/compras/${guardada.id}`, { state: { guardada: true } })
    }
  }

  const campos = { ...camposDeError(error), ...locales }
  const mostrados = Object.keys(campos)
  const poner = (campo) => (e) => setEncabezado((h) => ({ ...h, [campo]: e.target.value }))

  return (
    <section className="pantalla" aria-labelledby="t-cn">
      <Encabezado id="t-cn" titulo="Nueva compra" migas={<><Link to="/compras">Compras</Link> / Nueva compra</>} />
      {provs.length === 0 && (
        <Aviso tipo="info" titulo="No hay proveedores activos">
          Registra un proveedor antes de anotar una compra: <Link to="/proveedores/nuevo">Nuevo proveedor</Link>.
        </Aviso>
      )}
      {borrador && (
        <Aviso tipo="info" titulo="Recuperamos lo que habías escrito">
          La sesión se cerró antes de guardar la compra. Revisa los datos y guárdala.
        </Aviso>
      )}
      {variantesIncompletas && (
        <Aviso tipo="info">
          La lista de variantes muestra solo las primeras {TOPE_LISTAS}; las demás no se pueden elegir aquí.
        </Aviso>
      )}
      <AvisoError error={error} titulo="No se guardó la compra" camposMostrados={mostrados.filter((c) => c !== 'articulos')} />
      <form className="tarjeta" onSubmit={guardar} noValidate ref={formulario}>
        <div className="filtros" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(14rem,1fr))' }}>
          <Campo id="n-prov" etiqueta="Proveedor" requerido error={campos.proveedor_id}>
            {(p) => (
              <select {...p} value={encabezado.proveedor_id} onChange={poner('proveedor_id')}>
                <option value="">Elige un proveedor</option>
                {provs.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.nombre}
                  </option>
                ))}
              </select>
            )}
          </Campo>
          <Campo id="n-doc" etiqueta="Número de documento" error={campos.numero_documento}>
            {(p) => <input {...p} type="text" maxLength={50} value={encabezado.numero_documento} onChange={poner('numero_documento')} />}
          </Campo>
          <Campo id="n-notas" etiqueta="Notas (opcional)" error={campos.notas}>
            {(p) => <input {...p} type="text" maxLength={2000} value={encabezado.notas} onChange={poner('notas')} />}
          </Campo>
        </div>
        <h2>Artículos de la compra</h2>
        {campos.articulos && <p className="error-campo">Error: {campos.articulos}</p>}
        <Tabla etiqueta="Artículos de la compra">
            <thead>
              <tr>
                <th scope="col">Variante</th>
                <th scope="col">Cantidad</th>
                <th scope="col">Costo unitario (B/.)</th>
                <th scope="col"><span className="solo-lector">Acción</span></th>
              </tr>
            </thead>
            <tbody>
              {filas.map((fila, i) => {
                const n = i + 1
                const e = (campo) => campos[`articulos.${i}.${campo}`]
                const idError = (campo) => (e(campo) ? `n-${fila.clave}-${campo}-error` : undefined)
                return (
                  <tr key={fila.clave}>
                    <td className="col-variante">
                      <select
                        aria-label={`Variante del artículo ${n}`}
                        aria-invalid={e('variante_id') ? 'true' : undefined}
                        aria-describedby={idError('variante_id')}
                        value={fila.variante_id}
                        onChange={(ev) => elegirVariante(fila.clave, ev.target.value)}
                      >
                        <option value="">Elige una variante</option>
                        {vars.map((v) => (
                          <option key={v.id} value={v.id}>
                            {nombreVariante(v)}
                          </option>
                        ))}
                      </select>
                      {e('variante_id') && <span className="error-campo" id={idError('variante_id')}>Error: {e('variante_id')}</span>}
                    </td>
                    <td>
                      <input
                        type="number" min="1" step="1" style={{ width: '7rem' }}
                        aria-label={`Cantidad del artículo ${n}`}
                        aria-invalid={e('cantidad') ? 'true' : undefined}
                        aria-describedby={idError('cantidad')}
                        value={fila.cantidad}
                        onChange={(ev) => cambiarFila(fila.clave, { cantidad: ev.target.value })}
                      />
                      {e('cantidad') && <span className="error-campo" id={idError('cantidad')}>Error: {e('cantidad')}</span>}
                    </td>
                    <td>
                      <input
                        type="text" inputMode="decimal" style={{ width: '8rem' }}
                        aria-label={`Costo unitario del artículo ${n}`}
                        aria-invalid={e('costo_unitario') ? 'true' : undefined}
                        aria-describedby={idError('costo_unitario')}
                        value={fila.costo_unitario}
                        onChange={(ev) => cambiarFila(fila.clave, { costo_unitario: ev.target.value })}
                      />
                      {e('costo_unitario') && <span className="error-campo" id={idError('costo_unitario')}>Error: {e('costo_unitario')}</span>}
                    </td>
                    <td>
                      <button
                        className="btn btn-sec btn-chico"
                        type="button"
                        aria-label={`Quitar el artículo ${n}`}
                        disabled={filas.length === 1}
                        onClick={() => setFilas((fs) => fs.filter((f) => f.clave !== fila.clave))}
                      >
                        Quitar
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </Tabla>
        <div>
          <button className="btn btn-sec" type="button" onClick={() => setFilas((fs) => [...fs, nuevaFila()])}>
            Agregar otro artículo
          </button>
        </div>
        <Aviso tipo="info" titulo="El total aparece al guardar">
          El sistema lo calcula cuando guardas la compra. Una variante no puede repetirse en la misma compra. Guardar la compra aumenta el stock, pero no cambia el costo del catálogo.
        </Aviso>
        <div className="botones">
          <button className="btn" type="submit" disabled={enviando}>
            {enviando ? 'Guardando…' : 'Guardar compra'}
          </button>
          <Link className="btn btn-sec" to="/compras" onClick={() => borrarBorradorCompra(usuario.id)}>
            Cancelar
          </Link>
        </div>
      </form>
    </section>
  )
}

export default function CompraNueva() {
  useTitulo('Nueva compra')
  // Solo los proveedores activos aparecen al elegir (api.md, sección 6).
  const datos = useCargar(
    async () => ({
      provs: await cargarTodas(proveedores.listar, { activo: true }),
      vars: await cargarTodas(variantes.listar),
    }),
    'nueva-compra',
  )
  if (datos.cargando) return <Cargando texto="Cargando proveedores y variantes…" filas={3} columnas={3} />
  if (datos.error) return <ErrorCarga error={datos.error} alReintentar={datos.recargar} />
  return <Formulario provs={datos.datos.provs.items} vars={datos.datos.vars.items} variantesIncompletas={datos.datos.vars.incompleta} />
}
