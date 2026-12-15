import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'
import { instalarFetchFalso } from './fetchFalso.js'

// Dibuja la aplicación completa en una ruta, con la API falsa y la sesión de un rol ya iniciada
// (rol: 'administrador' | 'vendedor' | null para sin sesión).
// `almacen`: claves de sessionStorage que ya existen al abrir (por ejemplo, un carrito guardado).
export function renderizarApp(ruta, { rol = 'administrador', api, almacen = {} } = {}) {
  const falso = instalarFetchFalso(api)
  sessionStorage.clear()
  if (rol) sessionStorage.setItem('percha.token', rol === 'administrador' ? 'token-admin' : 'token-vendedor')
  for (const [clave, valor] of Object.entries(almacen)) sessionStorage.setItem(clave, typeof valor === 'string' ? valor : JSON.stringify(valor))
  const usuario = userEvent.setup()
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <App />
    </MemoryRouter>,
  )
  return { ...falso, usuario }
}

export async function esperarProductos() {
  return screen.findByRole('heading', { name: 'Productos', level: 1 })
}
