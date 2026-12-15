import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { inventario, variantes } from '../api/servicios.js'
import { Aviso, AvisoError } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { camposDeError } from '../utilidades/errores.js'
import { fechaHora, TIPOS_MOVIMIENTO } from '../utilidades/formato.js'
import { cargarTodas, claveDeFiltros, leerPagina, nombreVariante, TOPE_LISTAS, useCargar, useTitulo } from '../utilidades/hooks.js'

const TAMANO = 20
const FILTROS = ['variante_id', 'tipo', 'usuario_id', 'desde', 'hasta']

function cantidadConSigno(n) {
  return n > 0 ? (
    <span>
      <strong>+{n}</strong> (entra)
    </span>
  ) : (
    <span>
      <strong>−{Math.abs(n)}</strong> (sale)
    </span>
  )
}

// El formulario se vuelve a crear cada vez que cambia la dirección (Atrás, menú, quitar filtros),
// así siempre muestra lo que dice la URL.
function FormularioFiltros({ inicial, variantes: lista, errorHasta, alFiltrar, alQuitar, hayFiltros }) {
  const [filtro, setFiltro] = useState(inicial)
  const poner = (campo) => (e) => setFiltro((f) => ({ ...f, [campo]: e.target.value }))
  return (
    <form
      className="filtros tarjeta filtros-fila"
      aria-label="Filtrar movimientos"
      onSubmit={(e) => {
        e.preventDefault()
        alFiltrar(filtro)
      }}
    >
      <div className="campo">
        <label htmlFor="m-var">Variante</label>
        <select id="m-var" value={filtro.variante_id} onChange={poner('variante_id')}>
          <option value="">Todas las variantes</option>
          {lista.map((v) => (
            <option key={v.id} value={v.id}>
              {nombreVariante(v)}
            </option>
          ))}
        </select>
      </div>
      <div className="campo">
        <label htmlFor="m-tipo">Tipo de movimiento</label>
        <select id="m-tipo" value={filtro.tipo} onChange={poner('tipo')}>
          <option value="">Todos los tipos</option>
          {Object.entries(TIPOS_MOVIMIENTO).map(([valor, texto]) => (
            <option key={valor} value={valor}>
              {texto}
            </option>
          ))}
        </select>
      </div>
      <div className="campo">
        <label htmlFor="m-d">Desde</label>
        <input id="m-d" type="date" value={filtro.desde} onChange={poner('desde')} />
      </div>
      <div className="campo">
        <label htmlFor="m-h">Hasta</label>
        <input id="m-h" type="date" value={filtro.hasta} onChange={poner('hasta')} aria-invalid={errorHasta ? 'true' : undefined} aria-describedby={errorHasta ? 'm-h-error' : undefined} />
        {errorHasta && <span className="error-campo" id="m-h-error">Error: {errorHasta}</span>}
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Filtrar
        </button>
        {hayFiltros && (
          <button className="btn btn-sec" type="button" onClick={alQuitar}>
            Quitar filtros
          </button>
        )}
      </div>
    </form>
  )
}

export default function Movimientos() {
  const [parametros, setParametros] = useSearchParams()
  const ubicacion = useLocation()
  const actuales = Object.fromEntries(FILTROS.map((f) => [f, parametros.get(f) ?? '']))
  const pagina = leerPagina(parametros)
  useTitulo('Movimientos de inventario')
  const hayFiltros = FILTROS.some((f) => actuales[f])

  const lista = useCargar(
    () => inventario.movimientos({ ...actuales, pagina, tamano: TAMANO }),
    `${FILTROS.map((f) => actuales[f]).join('|')}|${pagina}`,
  )
  const vars = useCargar(() => cargarTodas(variantes.listar), 'variantes')

  function filtrar(valores) {
    const siguiente = {}
    for (const [clave, valor] of Object.entries(valores)) if (valor.trim()) siguiente[clave] = valor.trim()
    setParametros(siguiente)
  }
  // Filtrar por una persona conserva los demás filtros y vuelve a la primera página.
  function filtrarPorUsuario(usuario) {
    const siguiente = new URLSearchParams(parametros)
    siguiente.set('usuario_id', String(usuario.id))
    siguiente.delete('pagina')
    setParametros(siguiente, { state: { usuarioFiltro: usuario } })
  }
  function quitarUsuario() {
    const siguiente = new URLSearchParams(parametros)
    siguiente.delete('usuario_id')
    siguiente.delete('pagina')
    setParametros(siguiente)
  }

  const todas = vars.datos?.items ?? []
  const seleccionada = todas.find((v) => String(v.id) === actuales.variante_id)
  const campos = camposDeError(lista.error)
  const recordado = ubicacion.state?.usuarioFiltro
  const nombreUsuario =
    (String(recordado?.id) === actuales.usuario_id ? recordado.nombre : null) ??
    lista.datos?.items.find((m) => String(m.usuario.id) === actuales.usuario_id)?.usuario.nombre

  return (
    <section className="pantalla" aria-labelledby="t-mov">
      <div className="cabecera">
        <h1 id="t-mov">Movimientos de inventario</h1>
        <div className="acciones">
          <Link className="btn btn-sec" to="/inventario/ajustes">
            Ajustar inventario
          </Link>
        </div>
      </div>
      {ubicacion.state?.aviso && <Aviso tipo="ok" titulo={ubicacion.state.aviso} />}
      <FormularioFiltros
        key={claveDeFiltros(parametros)}
        inicial={actuales}
        variantes={todas}
        errorHasta={campos.hasta}
        alFiltrar={filtrar}
        alQuitar={() => setParametros({})}
        hayFiltros={hayFiltros}
      />
      {vars.datos?.incompleta && (
        <Aviso tipo="info">
          La lista de variantes muestra solo las primeras {TOPE_LISTAS} de {vars.datos.total}.
        </Aviso>
      )}
      {actuales.usuario_id && (
        <Aviso
          tipo="info"
          acciones={
            <button className="btn btn-sec btn-chico" type="button" onClick={quitarUsuario}>
              Quitar este filtro
            </button>
          }
        >
          Solo movimientos de {nombreUsuario ?? `el usuario n.º ${actuales.usuario_id}`}.
        </Aviso>
      )}
      {seleccionada && (
        <p className="ayuda">
          Variante {seleccionada.sku} ({seleccionada.producto.nombre}, {seleccionada.talla} {seleccionada.color}): stock actual <strong>{seleccionada.stock}</strong>.
        </p>
      )}
      {lista.cargando && <Cargando texto="Cargando movimientos…" columnas={7} />}
      {lista.error && lista.error.estado === 422 && <AvisoError error={lista.error} titulo="Revisa los filtros" camposMostrados={['hasta']} />}
      {lista.error && lista.error.estado !== 422 && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="movimientos" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={hayFiltros ? 'No hay movimientos con esos filtros' : 'Todavía no hay movimientos'}
          texto={hayFiltros ? 'Prueba con otra variante, otro tipo o con otras fechas.' : 'Aparecerán cuando haya compras, ventas o ajustes.'}
        >
          {hayFiltros && (
            <button className="btn" type="button" onClick={() => setParametros({})}>
              Quitar filtros
            </button>
          )}
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Movimientos de inventario" compacta>
            <caption>
              Movimientos <span className="ayuda">El más reciente primero</span>
            </caption>
            <thead>
              <tr>
                <th scope="col">Fecha y hora</th>
                <th scope="col">Variante</th>
                <th scope="col">Tipo</th>
                <th scope="col" className="num">Cantidad</th>
                <th scope="col" className="num">Stock resultante</th>
                <th scope="col">Motivo</th>
                <th scope="col">Usuario</th>
              </tr>
            </thead>
            <tbody>
              {lista.datos.items.map((m) => (
                <tr key={m.id}>
                  <td>{fechaHora(m.fecha)}</td>
                  <td className="sku">{m.sku}</td>
                  <td className="tipo">{TIPOS_MOVIMIENTO[m.tipo] ?? m.tipo}</td>
                  <td className="num">{cantidadConSigno(m.cantidad)}</td>
                  <td className="num">{m.stock_resultante}</td>
                  <td className="libre">{m.motivo}</td>
                  <td>
                    <button
                      className="boton-enlace"
                      type="button"
                      onClick={() => filtrarPorUsuario(m.usuario)}
                      aria-label={`Ver solo los movimientos de ${m.usuario.nombre}`}
                    >
                      {m.usuario.nombre}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="movimiento" plural="movimientos" />
        </>
      )}
    </section>
  )
}
