import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useSesion } from '../sesion/SesionContext.jsx'
import { mayuscula } from '../utilidades/formato.js'
import LimiteErrores from './LimiteErrores.jsx'
import Marca from './Marca.jsx'

// El menú depende solo del rol que devolvió el backend. Lo que el rol no puede usar ni se dibuja.
const ICONOS = {
  '/productos': 'M4 8l4-4c1 2 7 2 8 0l4 4-3 3v9H7v-9Z',
  '/categorias': 'M4 5h6v6H4ZM14 5h6v6h-6ZM4 15h6v5H4ZM14 15h6v5h-6Z',
  '/proveedores': 'M3 7h11v10H3ZM14 10h4l3 3v4h-7M7 19h.01M17 19h.01',
  '/compras': 'M5 8h14l-1 12H6ZM9 8a3 3 0 0 1 6 0',
  '/inventario/ajustes': 'M5 4v16M12 4v16M19 4v16M3 9h4M10 15h4M17 8h4',
  '/inventario/movimientos': 'M4 8h14l-3-3M20 16H6l3 3',
}
const MENU_ADMINISTRADOR = [
  { titulo: 'Catálogo', enlaces: [['/productos', 'Productos'], ['/categorias', 'Categorías']] },
  { titulo: 'Abastecimiento', enlaces: [['/proveedores', 'Proveedores'], ['/compras', 'Compras']] },
  { titulo: 'Inventario', enlaces: [['/inventario/ajustes', 'Ajustar inventario'], ['/inventario/movimientos', 'Movimientos']] },
]
const MENU_VENDEDOR = [{ titulo: 'Catálogo', enlaces: [['/productos', 'Productos']] }]

export default function Layout() {
  const { usuario, esAdministrador, cerrarSesion } = useSesion()
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const principal = useRef(null)
  const botonMenu = useRef(null)
  // En celular el menú se abre con un botón; se cierra solo al cambiar de pantalla (queda ligado a la dirección en que se abrió).
  const [abiertoEn, setAbiertoEn] = useState(null)
  const abierto = abiertoEn === ubicacion.pathname

  // Al cambiar de pantalla el foco pasa al contenido, para quien navega con teclado o lector de pantalla.
  useEffect(() => {
    principal.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [ubicacion.pathname])

  const grupos = esAdministrador ? MENU_ADMINISTRADOR : MENU_VENDEDOR

  return (
    <div className="app">
      <a className="saltar" href="#contenido" onClick={(e) => { e.preventDefault(); principal.current?.focus() }}>
        Saltar al contenido
      </a>
      <aside
        className="menu"
        onKeyDown={(e) => {
          if (e.key === 'Escape' && abierto) {
            setAbiertoEn(null)
            botonMenu.current?.focus()
          }
        }}
      >
        <div className="menu-barra">
          <div className="marca">
            <Marca />
            Percha
          </div>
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
        <nav aria-label="Menú principal">
          <div>
            {grupos.map((grupo) => (
              <div key={grupo.titulo} className="grupo">
                <h2 className="solo-lector">{grupo.titulo}</h2>
                <ul>
                  {grupo.enlaces.map(([ruta, texto]) => (
                    <li key={ruta}>
                      <NavLink to={ruta} end={ruta === '/inventario/ajustes'}>
                        <svg viewBox="0 0 24 24" aria-hidden="true">
                          <path d={ICONOS[ruta]} />
                        </svg>
                        {texto}
                      </NavLink>
                    </li>
                  ))}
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
            onClick={() => {
              // Cerrar a mano no deja "destino": el siguiente usuario entra a Productos.
              navegar('/iniciar-sesion', { replace: true })
              cerrarSesion()
            }}
          >
            Cerrar sesión
          </button>
        </div>
        </div>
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
