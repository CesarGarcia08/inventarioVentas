import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

describe('proveedores', () => {
  it('lista con sus estados y filtra por estado', async () => {
    const { usuario, api } = renderizarApp('/proveedores')
    expect(await screen.findByRole('row', { name: /Textiles del Istmo/ })).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /Distribuidora Colón Moda/ })).getByText('Inactivo')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /Accesorios Bocas/ })).getAllByText('—').length).toBeGreaterThan(0)
    await usuario.selectOptions(screen.getByLabelText('Estado'), 'Solo inactivos')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    await waitFor(() => expect(screen.queryByRole('row', { name: /Textiles del Istmo/ })).not.toBeInTheDocument())
    expect(api.solicitudes.filter((s) => s.ruta === '/proveedores').at(-1).consulta.activo).toBe('false')
  })

  it('crea un proveedor y los datos opcionales vacíos van como null', async () => {
    const { usuario, api } = renderizarApp('/proveedores/nuevo')
    await usuario.type(await screen.findByLabelText(/Nombre del proveedor/), 'Telas del Sur')
    await usuario.click(screen.getByRole('button', { name: 'Guardar proveedor' }))
    expect(await screen.findByText('Proveedor guardado.')).toBeInTheDocument()
    expect(api.solicitudes.find((s) => s.metodo === 'POST').cuerpo).toEqual({ nombre: 'Telas del Sur', contacto: null, telefono: null, email: null })
  })

  it('pide el nombre', async () => {
    const { usuario } = renderizarApp('/proveedores/nuevo')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar proveedor' }))
    expect(screen.getByText('Error: Escribe el nombre del proveedor.')).toBeInTheDocument()
  })

  it('edita y desactiva un proveedor abierto por su dirección (se busca en el listado)', async () => {
    const { usuario, api } = renderizarApp('/proveedores/2/editar')
    expect(await screen.findByLabelText(/Nombre del proveedor/)).toHaveValue('Confecciones Pacífico')
    await usuario.selectOptions(screen.getByLabelText('Estado'), 'Inactivo')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    expect(api.datos.proveedores.find((p) => p.id === 2).activo).toBe(false)
  })

  it('un proveedor inexistente da un error claro', async () => {
    renderizarApp('/proveedores/999/editar')
    expect(await screen.findByRole('alert')).toHaveTextContent('El proveedor n.º 999 no existe o ya no está disponible.')
  })
})

describe('compras', () => {
  it('lista la más reciente primero, con el total que dio la API', async () => {
    renderizarApp('/compras')
    await screen.findByRole('row', { name: /F-0091/ })
    const filas = screen.getAllByRole('row')
    expect(filas[1]).toHaveTextContent('#12')
    expect(filas[1]).toHaveTextContent('B/. 240.00')
    expect(filas[1]).toHaveTextContent('Textiles del Istmo')
    expect(filas[1]).toHaveTextContent('12/12/2026')
  })

  it('filtra por proveedor y fechas, y muestra el error de fechas invertidas de la API', async () => {
    const { usuario, api } = renderizarApp('/compras')
    await screen.findByRole('row', { name: /F-0091/ })
    await usuario.selectOptions(screen.getByLabelText('Proveedor'), 'Confecciones Pacífico')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    await waitFor(() => expect(screen.queryByRole('row', { name: /F-0091/ })).not.toBeInTheDocument())
    expect(screen.getByRole('row', { name: /F-0420/ })).toBeInTheDocument()
    expect(api.solicitudes.filter((s) => s.ruta === '/compras').at(-1).consulta.proveedor_id).toBe('2')

    await usuario.type(screen.getByLabelText('Desde'), '2026-12-10')
    await usuario.type(screen.getByLabelText('Hasta'), '2026-12-01')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    await waitFor(() => expect(screen.getByLabelText('Hasta')).toHaveAttribute('aria-invalid', 'true'))
    expect(screen.getByText('Error: No puede ser anterior a desde.')).toBeInTheDocument()
  })

  it('el detalle muestra artículos, SKU y costos como texto', async () => {
    renderizarApp('/compras/12')
    expect(await screen.findByRole('heading', { name: 'Compra #12' })).toBeInTheDocument()
    expect(screen.getByText('CAM-M-AZU')).toBeInTheDocument()
    expect(screen.getByText('B/. 22.00')).toBeInTheDocument()
    expect(screen.queryByText('Compra guardada')).not.toBeInTheDocument()
  })

  it('una compra inexistente muestra el 404', async () => {
    renderizarApp('/compras/999')
    expect(await screen.findByRole('alert')).toHaveTextContent('La compra n.º 999 no existe o ya no está disponible.')
    expect(screen.getByRole('link', { name: 'Ir a compras' })).toHaveAttribute('href', '/compras')
  })

  it('registra una compra: sugiere el costo, envía números enteros y dinero como texto', async () => {
    const { usuario, api } = renderizarApp('/compras/nueva')
    await usuario.selectOptions(await screen.findByLabelText(/Proveedor/), 'Textiles del Istmo')
    await usuario.type(screen.getByLabelText('Número de documento'), 'F-0500')
    await usuario.selectOptions(screen.getByLabelText('Variante del artículo 1'), 'Jean slim, 34 negro (JEAN-34-NEG)')
    expect(screen.getByLabelText('Costo unitario del artículo 1')).toHaveValue('22.00')
    await usuario.clear(screen.getByLabelText('Cantidad del artículo 1'))
    await usuario.type(screen.getByLabelText('Cantidad del artículo 1'), '10')
    await usuario.click(screen.getByRole('button', { name: 'Guardar compra' }))
    expect(await screen.findByText('Compra guardada')).toBeInTheDocument()
    expect(screen.getAllByText('B/. 220.00').length).toBeGreaterThan(0)
    expect(api.solicitudes.find((s) => s.metodo === 'POST' && s.ruta === '/compras').cuerpo).toEqual({
      proveedor_id: 4,
      numero_documento: 'F-0500',
      notas: null,
      articulos: [{ variante_id: 16, cantidad: 10, costo_unitario: '22.00' }],
    })
  })

  it('agrega y quita artículos; no deja quitar el único', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await screen.findByLabelText(/Proveedor/)
    expect(screen.getByRole('button', { name: 'Quitar el artículo 1' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'Agregar otro artículo' }))
    expect(screen.getByLabelText('Variante del artículo 2')).toBeInTheDocument()
    await usuario.click(screen.getByRole('button', { name: 'Quitar el artículo 2' }))
    expect(screen.queryByLabelText('Variante del artículo 2')).not.toBeInTheDocument()
  })

  it('pide proveedor y datos de cada artículo sin llamar a la API', async () => {
    const { usuario, api } = renderizarApp('/compras/nueva')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar compra' }))
    expect(screen.getByText('Error: Elige un proveedor.')).toBeInTheDocument()
    expect(screen.getByText('Error: Elige una variante.')).toBeInTheDocument()
    expect(screen.getByText('Error: Escribe el costo.')).toBeInTheDocument()
    expect(api.solicitudes.some((s) => s.metodo === 'POST')).toBe(false)
  })

  it('la variante repetida la rechaza la API y el error se ve', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await usuario.selectOptions(await screen.findByLabelText(/Proveedor/), 'Textiles del Istmo')
    await usuario.click(screen.getByRole('button', { name: 'Agregar otro artículo' }))
    for (const n of [1, 2]) {
      await usuario.selectOptions(screen.getByLabelText(`Variante del artículo ${n}`), 'Jean slim, 34 negro (JEAN-34-NEG)')
    }
    await usuario.click(screen.getByRole('button', { name: 'Guardar compra' }))
    expect(await screen.findByText('Error: Una variante no puede repetirse en la misma compra.')).toBeInTheDocument()
  })

  it('un error de costo de la API llega a la fila correcta', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await usuario.selectOptions(await screen.findByLabelText(/Proveedor/), 'Textiles del Istmo')
    await usuario.selectOptions(screen.getByLabelText('Variante del artículo 1'), 'Jean slim, 34 negro (JEAN-34-NEG)')
    const costo = screen.getByLabelText('Costo unitario del artículo 1')
    await usuario.clear(costo)
    await usuario.type(costo, '2x')
    await usuario.click(screen.getByRole('button', { name: 'Guardar compra' }))
    await waitFor(() => expect(costo).toHaveAttribute('aria-invalid', 'true'))
    expect(costo).toHaveAccessibleDescription(/Use un monto positivo/)
  })

  it('avisa si no hay proveedores activos', async () => {
    const api = crearApiFalsa()
    api.datos.proveedores.forEach((p) => { p.activo = false })
    renderizarApp('/compras/nueva', { api })
    expect(await screen.findByText('No hay proveedores activos')).toBeInTheDocument()
  })
})
