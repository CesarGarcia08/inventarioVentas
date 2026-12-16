import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useSesion } from '../sesion/SesionContext.jsx'
import { mayuscula } from '../utilidades/formato.js'
import LimiteErrores from './LimiteErrores.jsx'
import Marca from './Marca.jsx'

// El menú depende solo del rol que devolvió el backend. Lo que el rol no puede usar ni se dibuja.
const ICONOS = {
  '/': 'M4 11 12 4l8 7v9h-5v-6H9v6H4Z',
  '/productos': 'M4 8l4-4c1 2 7 2 8 0l4 4-3 3v9H7v-9Z',
  '/categorias': 'M4 5h6v6H4ZM14 5h6v6h-6ZM4 15h6v5H4ZM14 15h6v5h-6Z',
  '/proveedores': 'M3 7h11v10H3ZM14 10h4l3 3v4h-7M7 19h.01M17 19h.01',
  '/compras': 'M5 8h14l-1 12H6ZM9 8a3 3 0 0 1 6 0',
  '/ventas/nueva': 'M4 5h2l2 10h9l2-7H7M10 19h.01M17 19h.01',
  '/ventas': 'M6 3h12v18l-3-2-3 2-3-2-3 2ZM9 8h6M9 12h6',
  '/devoluciones': 'M9 7 4 12l5 5M4 12h11a5 5 0 0 1 0 10h-3',
  '/promociones': 'M4 12 12 4h8v8l-8 8ZM15.5 8.5h.01',
  '/inventario/ajustes': 'M5 4v16M12 4v16M19 4v16M3 9h4M10 15h4M17 8h4',
  '/inventario/movimientos': 'M4 8h14l-3-3M20 16H6l3 3',
  '/reportes': 'M5 20V10M12 20V4M19 20v-7M3 20h18',
  '/alertas': 'M6 17h12l-1.5-2v-5a4.5 4.5 0 0 0-9 0v5ZM10 20a2 2 0 0 0 4 0',
  '/asistente': 'M4 5h16v11H9l-5 4ZM8 9h8M8 12h5',
  '/vendedores': 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM3 20a6 6 0 0 1 12 0M16 4.5a3.5 3.5 0 0 1 0 6M18 14.5a6 6 0 0 1 3 5.5',
  '/perfil': 'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21a8 8 0 0 1 16 0',
}
// Ventas, devoluciones y promociones las usan los dos roles; el vendedor ve las promociones vigentes, sin editarlas.
const GRUPO_VENTAS = {
  titulo: 'Ventas',
  enlaces: [['/ventas/nueva', 'Nueva venta'], ['/ventas', 'Ventas'], ['/devoluciones', 'Devoluciones'], ['/promociones', 'Promociones']],
}
const MENU_ADMINISTRADOR = [
  { titulo: 'Catálogo', enlaces: [['/', 'Inicio'], ['/productos', 'Productos'], ['/categorias', 'Categorías']] },
  GRUPO_VENTAS,
  { titulo: 'Abastecimiento', enlaces: [['/proveedores', 'Proveedores'], ['/compras', 'Compras']] },
  { titulo: 'Inventario', enlaces: [['/inventario/ajustes', 'Ajustar inventario'], ['/inventario/movimientos', 'Movimientos']] },
  { titulo: 'Negocio', enlaces: [['/reportes', 'Reportes'], ['/alertas', 'Alertas de stock'], ['/asistente', 'Asistente de IA']] },
  { titulo: 'Equipo', enlaces: [['/vendedores', 'Vendedores'], ['/perfil', 'Mi perfil']] },
]
const MENU_VENDEDOR = [{ titulo: 'Catálogo', enlaces: [['/', 'Inicio'], ['/productos', 'Productos']] }, GRUPO_VENTAS]

// En escritorio el menú se puede reducir a solo los iconos. Se recuerda en este navegador, sin datos de la persona.
const CLAVE_MENU = 'percha.menu'
function leerMenuReducido() {
  try {
    return localStorage.getItem(CLAVE_MENU) === 'reducido'
  } catch {
    return false // sin localStorage el menú abre expandido
  }
}
function guardarMenuReducido(reducido) {
  try {
    localStorage.setItem(CLAVE_MENU, reducido ? 'reducido' : 'expandido')
  } catch {
    // no se recuerda, pero el menú cambia igual
  }
}

export default function Layout() {
  const { usuario, esAdministrador, cerrarSesion } = useSesion()
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const principal = useRef(null)
  const botonMenu = useRef(null)
  // En celular el menú se abre con un botón; se cierra solo al cambiar de pantalla (queda ligado a la dirección en que se abrió).
  const [abiertoEn, setAbiertoEn] = useState(null)
  const abierto = abiertoEn === ubicacion.pathname
  const [reducido, setReducido] = useState(leerMenuReducido)
  // Con el menú reducido, el nombre del icono señalado sale al lado. Va en posición fija para que el menú no lo recorte.
  const [globo, setGlobo] = useState(null)
  const alternarMenu = () => {
    guardarMenuReducido(!reducido)
    setReducido(!reducido)
    setGlobo(null)
  }
  const mostrarNombre = (e) => {
    const elemento = reducido ? e.target.closest('[data-nombre]') : null
    if (!elemento) return setGlobo(null)
    const r = elemento.getBoundingClientRect()
    return setGlobo({ texto: elemento.dataset.nombre, arriba: r.top + r.height / 2, izquierda: r.right + 10 })
  }
  const ocultarNombre = () => setGlobo(null)

  // Al cambiar de pantalla el foco pasa al contenido, para quien navega con teclado o lector de pantalla.
  useEffect(() => {
    principal.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [ubicacion.pathname])

  const grupos = esAdministrador ? MENU_ADMINISTRADOR : MENU_VENDEDOR

  return (
    <div className={`app${reducido ? ' menu-reducido' : ''}`}>
      <a className="saltar" href="#contenido" onClick={(e) => { e.preventDefault(); principal.current?.focus() }}>
        Saltar al contenido
      </a>
      <aside
        className="menu"
        onMouseOver={mostrarNombre}
        onMouseLeave={ocultarNombre}
        onFocus={mostrarNombre}
        onBlur={ocultarNombre}
        onKeyDown={(e) => {
          if (e.key === 'Escape') ocultarNombre()
          if (e.key === 'Escape' && abierto) {
            setAbiertoEn(null)
            botonMenu.current?.focus()
          }
        }}
      >
        <div className="menu-barra">
          {/* En celular el logo es solo el logo; en escritorio es el botón que reduce o expande el menú (el CSS muestra uno). */}
          <div className="marca marca-celular">
            <Marca />
            Percha
          </div>
          <button
            type="button"
            className="marca marca-boton"
            aria-label={reducido ? 'Percha, expandir menú' : 'Percha, reducir menú'}
            aria-expanded={!reducido}
            aria-controls="menu-panel"
            data-nombre="Expandir menú"
            onClick={alternarMenu}
          >
            <Marca />
            <span className="nombre">Percha</span>
            <svg className="flecha" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M14 7l-5 5 5 5" />
            </svg>
          </button>
          <button
            type="button"
            className="menu-boton"
            ref={botonMenu}
            aria-expanded={abierto}
            aria-controls="menu-panel"
            onClick={() => setAbiertoEn(abierto ? null : ubicacion.pathname)}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
            Menú
          </button>
        </div>
        <div id="menu-panel" className={`menu-panel${abierto ? ' abierto' : ''}`}>
        <nav aria-label="Menú principal" onScroll={ocultarNombre}>
          <div>
            {grupos.map((grupo) => (
              <div key={grupo.titulo} className="grupo">
                <h2 className="solo-lector">{grupo.titulo}</h2>
                <ul>
                  {grupo.enlaces.map(([ruta, texto]) => {
                    const icono = (
                      <>
                        <svg viewBox="0 0 24 24" aria-hidden="true">
                          <path d={ICONOS[ruta]} />
                        </svg>
                        <span className="nombre">{texto}</span>
                      </>
                    )
                    // "Ventas" cubre el detalle y la devolución, pero no "Nueva venta", que tiene su propio enlace.
                    if (ruta === '/ventas') {
                      const activo = ubicacion.pathname.startsWith('/ventas') && ubicacion.pathname !== '/ventas/nueva'
                      return (
                        <li key={ruta}>
                          <Link to={ruta} data-nombre={texto} aria-current={activo ? 'page' : undefined}>
                            {icono}
                          </Link>
                        </li>
                      )
                    }
                    return (
                      <li key={ruta}>
                        <NavLink to={ruta} data-nombre={texto} end={ruta === '/' || ruta === '/inventario/ajustes' || ruta === '/ventas/nueva'}>
                          {icono}
                        </NavLink>
                      </li>
                    )
                  })}
                </ul>
              </div>
            ))}
          </div>
        </nav>
        <div className="sesion-menu">
          <span className="quien">
            <strong>{usuario.nombre}</strong>
            <span>{mayuscula(usuario.rol)}</span>
          </span>
          <button
            className="cerrar"
            type="button"
            data-nombre="Cerrar sesión"
            onClick={() => {
              // Cerrar a mano no deja "destino": el siguiente usuario entra a Inicio.
              navegar('/iniciar-sesion', { replace: true })
              cerrarSesion()
            }}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9" />
            </svg>
            <span className="nombre">Cerrar sesión</span>
          </button>
        </div>
        </div>
        {globo && (
          <span className="globo" aria-hidden="true" style={{ top: globo.arriba, left: globo.izquierda }}>
            {globo.texto}
          </span>
        )}
      </aside>

      <div className="principal">
        <main className="contenido" id="contenido" tabIndex={-1} ref={principal}>
          <LimiteErrores key={ubicacion.pathname}>
            <Outlet />
          </LimiteErrores>
        </main>
      </div>
    </div>
  )
}
