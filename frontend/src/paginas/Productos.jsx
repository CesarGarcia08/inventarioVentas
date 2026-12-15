import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { categorias, productos } from '../api/servicios.js'
import { Aviso } from '../componentes/Aviso.jsx'
import { Cargando, ErrorCarga, EstadoVacio } from '../componentes/Estados.jsx'
import Prenda from '../componentes/Prenda.jsx'
import Tabla from '../componentes/Tabla.jsx'
import Paginacion, { PaginaFueraDeRango } from '../componentes/Paginacion.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'
import { dinero } from '../utilidades/formato.js'
import { claveDeFiltros, leerPagina, useCargar, useTitulo } from '../utilidades/hooks.js'
import { AZUL_MEZCLILLA } from '../utilidades/prendas.js'

const TAMANO = 20

// Se vuelve a crear cuando cambia la dirección, así el formulario siempre muestra lo que dice la URL.
function FormularioFiltros({ inicial, categorias: cats, alBuscar, alQuitar }) {
  const [busqueda, setBusqueda] = useState(inicial.q)
  const [categoria, setCategoria] = useState(inicial.categoria_id)
  return (
    <form
      className="filtros tarjeta"
      role="search"
      aria-label="Buscar productos"
      onSubmit={(e) => {
        e.preventDefault()
        alBuscar({ q: busqueda.trim(), categoria_id: categoria })
      }}
    >
      <div className="campo">
        <label htmlFor="f-q">Buscar por nombre</label>
        <input id="f-q" type="search" placeholder="Por ejemplo: jean" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
      </div>
      <div className="campo">
        <label htmlFor="f-cat">Categoría</label>
        <select id="f-cat" value={categoria} onChange={(e) => setCategoria(e.target.value)}>
          <option value="">Todas las categorías</option>
          {cats.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nombre}
            </option>
          ))}
        </select>
      </div>
      <div className="botones">
        <button className="btn" type="submit">
          Buscar
        </button>
        <button className="btn btn-sec" type="button" onClick={alQuitar}>
          Quitar filtros
        </button>
      </div>
    </form>
  )
}

export default function Productos() {
  const { esAdministrador } = useSesion()
  const [parametros, setParametros] = useSearchParams()
  const ubicacion = useLocation()
  const q = parametros.get('q') ?? ''
  const categoriaId = parametros.get('categoria_id') ?? ''
  const activo = parametros.get('activo') ?? ''
  const pagina = leerPagina(parametros)
  useTitulo('Productos')
  const hayFiltros = Boolean(q || categoriaId || activo)

  const lista = useCargar(
    () =>
      productos.listar({
        q,
        categoria_id: categoriaId,
        activo: esAdministrador ? activo : undefined,
        pagina,
        tamano: TAMANO,
      }),
    `${q}|${categoriaId}|${activo}|${pagina}|${esAdministrador}`,
  )
  const cats = useCargar(() => categorias.listar(), 'categorias')

  function buscar(valores) {
    const siguiente = {}
    for (const [clave, valor] of Object.entries(valores)) if (valor) siguiente[clave] = valor
    if (esAdministrador && activo) siguiente.activo = activo // la pestaña elegida se conserva
    setParametros(siguiente)
  }
  // Las pestañas cambian solo el estado y conservan la búsqueda y la categoría.
  function enlaceEstado(valor) {
    const siguiente = new URLSearchParams(parametros)
    siguiente.delete('pagina')
    if (valor) siguiente.set('activo', valor)
    else siguiente.delete('activo')
    return { search: siguiente.toString() ? `?${siguiente.toString()}` : '' }
  }
  const quitarFiltros = () => setParametros({})

  // La columna de costo aparece solo si la API la envía (al vendedor no le llega).
  const mostrarCosto = lista.datos?.items.some((p) => 'precio_costo' in p) ?? false

  return (
    <section className="pantalla" aria-labelledby="t-productos">
      {ubicacion.state?.aviso && <Aviso tipo="info">{ubicacion.state.aviso}</Aviso>}
      <div className="cabecera">
        <h1 id="t-productos">Productos</h1>
        {esAdministrador && (
          <div className="acciones">
            <Link className="btn btn-sec" to="/categorias">
              Administrar categorías
            </Link>
            <Link className="btn" to="/productos/nuevo">
              Nuevo producto
            </Link>
          </div>
        )}
      </div>
      <FormularioFiltros
        key={claveDeFiltros(parametros)}
        inicial={{ q, categoria_id: categoriaId }}
        categorias={cats.datos ?? []}
        alBuscar={buscar}
        alQuitar={quitarFiltros}
      />

      {esAdministrador && (
        <nav className="pestanas" aria-label="Estado de los productos">
          {[['', 'Todos'], ['true', 'Activos'], ['false', 'Inactivos']].map(([valor, texto]) => (
            <Link key={texto} to={enlaceEstado(valor)} aria-current={activo === valor ? 'true' : undefined}>
              {texto}
            </Link>
          ))}
        </nav>
      )}
      {cats.error && (
        <Aviso tipo="error" titulo="No se pudieron cargar las categorías">
          El filtro por categoría no está disponible por ahora. {cats.error.mensaje}
        </Aviso>
      )}
      {lista.cargando && <Cargando texto="Cargando productos…" />}
      {lista.error && <ErrorCarga error={lista.error} alReintentar={lista.recargar} />}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total > 0 && (
        <PaginaFueraDeRango total={lista.datos.total} tamano={lista.datos.tamano} plural="productos" />
      )}
      {lista.datos && lista.datos.items.length === 0 && lista.datos.total === 0 && (
        <EstadoVacio
          titulo={q ? `No hay productos que coincidan con «${q}»` : hayFiltros ? 'No hay productos con esos filtros' : 'Todavía no hay productos'}
          texto={
            hayFiltros
              ? 'Prueba con otra palabra, revisa la ortografía o quita los filtros para ver todo el catálogo.'
              : esAdministrador
                ? 'Crea el primero para empezar a armar el catálogo.'
                : 'Cuando el administrador cree productos aparecerán aquí.'
          }
        >
          {hayFiltros && (
            <button className="btn" type="button" onClick={quitarFiltros}>
              Quitar filtros
            </button>
          )}
          {esAdministrador && (
            <Link className="btn btn-sec" to="/productos/nuevo">
              {q ? 'Crear este producto' : 'Nuevo producto'}
            </Link>
          )}
        </EstadoVacio>
      )}
      {lista.datos && lista.datos.items.length > 0 && (
        <>
          <Tabla etiqueta="Lista de productos">
              <caption>
                Productos <span className="ayuda">{lista.datos.total} en total, ordenados por nombre</span>
              </caption>
              <thead>
                <tr>
                  <th scope="col">Producto</th>
                  <th scope="col">Categoría</th>
                  <th scope="col" className="num">Precio de venta</th>
                  {mostrarCosto && <th scope="col" className="num">Costo de compra</th>}
                  {esAdministrador && <th scope="col">Estado</th>}
                </tr>
              </thead>
              <tbody>
                {lista.datos.items.map((p) => {
                  const apagado = p.activo ? '' : 'inactivo'
                  return (
                    <tr key={p.id} className={p.activo ? '' : 'fila-inactiva'}>
                      <th scope="row" className={`celda-producto ${apagado}`}>
                        <div className="producto-celda">
                          <div className="ficha">
                            <Prenda categoria={p.categoria.nombre} tono={AZUL_MEZCLILLA} />
                          </div>
                          <div>
                            <Link to={`/productos/${p.id}`}>{p.nombre}</Link>
                            <small>{p.categoria.nombre}</small>
                          </div>
                        </div>
                      </th>
                      <td className={`col-categoria ${apagado}`}>{p.categoria.nombre}</td>
                      <td className={`num ${apagado}`}>{dinero(p.precio_venta)}</td>
                      {mostrarCosto && <td className={`num ${apagado}`}>{'precio_costo' in p ? dinero(p.precio_costo) : '—'}</td>}
                      {esAdministrador && (
                        <td className={p.activo ? 'col-estado-activo' : ''}>{p.activo ? 'Activo' : <span className="etiqueta-estado">Inactivo</span>}</td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </Tabla>
          <Paginacion total={lista.datos.total} pagina={lista.datos.pagina} tamano={lista.datos.tamano} nombre="producto" plural="productos" />
        </>
      )}
    </section>
  )
}
