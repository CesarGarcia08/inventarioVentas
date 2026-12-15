import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const RUTAS_ADMIN = ['/promociones/nueva', '/promociones/4/editar', '/categorias', '/proveedores', '/proveedores/nuevo', '/compras', '/compras/nueva', '/inventario/ajustes', '/inventario/movimientos', '/productos/nuevo', '/productos/7/editar', '/productos/7/variantes/nueva', '/variantes/15/editar']

describe('roles', () => {
  it('el administrador ve su menú completo y las opciones aún no hechas como texto, no como enlaces', async () => {
    renderizarApp('/productos')
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    const enlaces = within(menu).getAllByRole('link').map((a) => a.textContent)
    expect(enlaces).toEqual(['Productos', 'Categorías', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones', 'Proveedores', 'Compras', 'Ajustar inventario', 'Movimientos'])
    expect(screen.queryByText('Más adelante')).not.toBeInTheDocument()
  })

  it('el vendedor ve Productos, Ventas, Devoluciones y Promociones, y nada de administración', async () => {
    renderizarApp('/productos', { rol: 'vendedor' })
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    expect(within(menu).getAllByRole('link').map((a) => a.textContent)).toEqual(['Productos', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones'])
    expect(screen.getByText('Luis Mora')).toBeInTheDocument()
    expect(screen.getByText('Vendedor')).toBeInTheDocument()
  })

  it.each(RUTAS_ADMIN)('el vendedor que escribe %s vuelve a Productos y no se piden datos', async (ruta) => {
    const api = crearApiFalsa()
    renderizarApp(ruta, { rol: 'vendedor', api })
    expect(await screen.findByText(/solo para administradores/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Productos', level: 1 })).toBeInTheDocument()
    const pedidas = api.solicitudes.map((s) => s.ruta)
    expect(pedidas.filter((r) => /compras|proveedores|inventario/.test(r))).toEqual([])
  })

  it.each(RUTAS_ADMIN)('el administrador puede abrir %s', async (ruta) => {
    renderizarApp(ruta)
    expect(await screen.findByRole('heading', { level: 1 })).toBeInTheDocument()
    expect(screen.queryByText(/solo para administradores/)).not.toBeInTheDocument()
  })

  it('el vendedor ve precios pero ninguna columna ni dato de costo, y solo productos activos', async () => {
    renderizarApp('/productos', { rol: 'vendedor' })
    expect(await screen.findByRole('link', { name: 'Jean slim' })).toBeInTheDocument()
    expect(screen.queryByText('Costo de compra')).not.toBeInTheDocument()
    expect(screen.queryByText('Gorra de lana')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Estado')).not.toBeInTheDocument()
    expect(screen.getByText('B/. 45.50')).toBeInTheDocument()
    expect(screen.queryByText('B/. 22.00')).not.toBeInTheDocument()
  })

  it('el detalle de producto del vendedor no tiene costo ni acciones de edición', async () => {
    renderizarApp('/productos/7', { rol: 'vendedor' })
    expect(await screen.findByRole('heading', { name: 'Jean slim', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('JEAN-32-NEG')).toBeInTheDocument()
    expect(screen.queryByText(/Costo de compra/)).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Editar|Agregar variante|Ajustar/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Desactivar/ })).not.toBeInTheDocument()
  })

  it('el vendedor ve un 404 de la API si abre un producto inactivo', async () => {
    renderizarApp('/productos/5', { rol: 'vendedor' })
    expect(await screen.findByRole('alert')).toHaveTextContent('El producto n.º 5 no existe o ya no está disponible.')
  })

  it('una ruta que no existe muestra una página de error amable', async () => {
    renderizarApp('/algo-que-no-existe')
    expect(await screen.findByRole('heading', { name: 'Página no encontrada' })).toBeInTheDocument()
  })
})
