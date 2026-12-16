import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const RUTAS_ADMIN = ['/promociones/nueva', '/promociones/4/editar', '/categorias', '/proveedores', '/proveedores/nuevo', '/compras', '/compras/nueva', '/inventario/ajustes', '/inventario/movimientos', '/productos/nuevo', '/productos/7/editar', '/productos/7/variantes/nueva', '/variantes/15/editar', '/reportes', '/alertas', '/asistente']

describe('roles', () => {
  it('el administrador ve su menú completo y las opciones aún no hechas como texto, no como enlaces', async () => {
    renderizarApp('/productos')
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    const enlaces = within(menu).getAllByRole('link').map((a) => a.textContent)
    expect(enlaces).toEqual(['Inicio', 'Productos', 'Categorías', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones', 'Proveedores', 'Compras', 'Ajustar inventario', 'Movimientos', 'Reportes', 'Alertas de stock', 'Asistente de IA', 'Vendedores', 'Mi perfil'])
    expect(screen.queryByText('Más adelante')).not.toBeInTheDocument()
  })

  it('el vendedor ve Inicio, Productos, Ventas, Devoluciones y Promociones, y nada de administración', async () => {
    renderizarApp('/productos', { rol: 'vendedor' })
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    expect(within(menu).getAllByRole('link').map((a) => a.textContent)).toEqual(['Inicio', 'Productos', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones'])
    expect(screen.getByText('Luis Mora')).toBeInTheDocument()
    expect(screen.getByText('Vendedor')).toBeInTheDocument()
  })

  it.each(RUTAS_ADMIN)('el vendedor que escribe %s vuelve a Productos y no se piden datos', async (ruta) => {
    const api = crearApiFalsa()
    renderizarApp(ruta, { rol: 'vendedor', api })
    expect(await screen.findByText(/solo para administradores/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Productos', level: 1 })).toBeInTheDocument()
    const pedidas = api.solicitudes.map((s) => s.ruta)
    expect(pedidas.filter((r) => /compras|proveedores|inventario|reportes|alertas|asistente/.test(r))).toEqual([])
  })

  it('el vendedor no ve el grupo Negocio ni sus enlaces, y tampoco por la URL con parámetros', async () => {
    const api = crearApiFalsa()
    renderizarApp('/reportes?desde=2026-12-01&hasta=2026-12-15', { rol: 'vendedor', api })
    expect(await screen.findByText(/solo para administradores/)).toBeInTheDocument()
    const menu = screen.getByRole('navigation', { name: 'Menú principal' })
    for (const nombre of ['Reportes', 'Alertas de stock', 'Asistente de IA', 'Vendedores', 'Mi perfil']) expect(within(menu).queryByRole('link', { name: nombre })).not.toBeInTheDocument()
    expect(within(menu).queryByRole('heading', { name: 'Negocio', hidden: true })).not.toBeInTheDocument()
    expect(api.solicitudes.filter((s) => /reportes|alertas|asistente/.test(s.ruta))).toEqual([])
  })

  it('el administrador tiene el grupo Negocio en el menú', async () => {
    renderizarApp('/productos')
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    expect(within(menu).getByRole('heading', { name: 'Negocio', hidden: true })).toBeInTheDocument()
    expect(within(menu).getByRole('link', { name: 'Reportes' })).toHaveAttribute('href', '/reportes')
    expect(within(menu).getByRole('link', { name: 'Alertas de stock' })).toHaveAttribute('href', '/alertas')
    expect(within(menu).getByRole('link', { name: 'Asistente de IA' })).toHaveAttribute('href', '/asistente')
  })

  it('el servidor también rechaza al vendedor: reportes, alertas y asistente dan 403 en la API falsa', () => {
    const api = crearApiFalsa()
    for (const [metodo, ruta, consulta] of [['GET', '/reportes/ventas-por-dia', { desde: '2026-12-01', hasta: '2026-12-02' }], ['GET', '/reportes/mas-vendidos', {}], ['GET', '/reportes/ganancia', { desde: '2026-12-01', hasta: '2026-12-02' }], ['GET', '/reportes/valor-inventario', {}], ['GET', '/alertas-stock', {}], ['POST', '/asistente/consultas', {}]]) {
      expect(api.responder({ metodo, ruta, consulta, cuerpo: { pregunta: 'x' }, token: 'token-vendedor' }).estado).toBe(403)
    }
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
