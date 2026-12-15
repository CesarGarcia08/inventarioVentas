import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderizarApp } from '../pruebas/ayudas.jsx'

describe('ajuste de inventario', () => {
  it('preselecciona la variante de la URL y muestra su stock', async () => {
    renderizarApp('/inventario/ajustes?variante=15')
    expect(await screen.findByLabelText(/^Variante/)).toHaveValue('15')
    expect(screen.getByText(/Stock actual de JEAN-32-NEG/)).toHaveTextContent('3 unidades')
  })

  it('cambia el campo según el tipo: cantidad o stock contado', async () => {
    const { usuario } = renderizarApp('/inventario/ajustes')
    expect(await screen.findByLabelText(/Cantidad que sale/)).toBeInTheDocument()
    await usuario.click(screen.getByLabelText(/Conteo físico/))
    expect(screen.getByLabelText(/Stock contado/)).toBeInTheDocument()
    expect(screen.queryByLabelText(/Cantidad que sale/)).not.toBeInTheDocument()
  })

  it('guarda un ajuste por daño y abre los movimientos de esa variante', async () => {
    const { usuario, api } = renderizarApp('/inventario/ajustes?variante=15')
    await usuario.type(await screen.findByLabelText(/Cantidad que sale/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Mancha de tinta')
    await usuario.click(screen.getByRole('button', { name: 'Guardar ajuste' }))
    expect(await screen.findByText('Ajuste guardado. El stock de JEAN-32-NEG ahora es 2.')).toBeInTheDocument()
    expect(await screen.findByRole('row', { name: /Mancha de tinta Ana/ })).toHaveTextContent('Ajuste por daño')
    expect(api.solicitudes.find((s) => s.ruta === '/inventario/ajustes').cuerpo).toEqual({ variante_id: 15, tipo: 'dano', motivo: 'Mancha de tinta', cantidad: 1 })
  })

  it('un conteo sin diferencia (422 SIN_DIFERENCIA) se ve en el aviso y en el campo', async () => {
    const { usuario, api } = renderizarApp('/inventario/ajustes?variante=15')
    await usuario.click(await screen.findByLabelText(/Conteo físico/))
    await usuario.type(screen.getByLabelText(/Stock contado/), '3')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Conteo de diciembre')
    await usuario.click(screen.getByRole('button', { name: 'Guardar ajuste' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El conteo coincide con el stock del sistema.')
    const campo = screen.getByLabelText(/Stock contado/)
    expect(campo).toHaveAttribute('aria-invalid', 'true')
    expect(campo).toHaveAccessibleDescription('Error: El conteo coincide con el stock del sistema.')
    expect(api.solicitudes.find((s) => s.ruta === '/inventario/ajustes').cuerpo).toMatchObject({ tipo: 'conteo', stock_contado: 3 })
    expect(api.solicitudes.find((s) => s.ruta === '/inventario/ajustes').cuerpo).not.toHaveProperty('cantidad')
  })

  it('un 409 STOCK_INSUFICIENTE muestra cuánto se pidió y cuánto hay', async () => {
    const { usuario } = renderizarApp('/inventario/ajustes?variante=15')
    await usuario.type(await screen.findByLabelText(/Cantidad que sale/), '5')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Se perdieron')
    await usuario.click(screen.getByRole('button', { name: 'Guardar ajuste' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No hay stock suficiente.')
    expect(aviso).toHaveTextContent('JEAN-32-NEG: pediste 5 y hay 3.')
  })

  it('pide variante, cantidad y motivo sin llamar a la API', async () => {
    const { usuario, api } = renderizarApp('/inventario/ajustes')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar ajuste' }))
    expect(screen.getByText('Error: Elige una variante.')).toBeInTheDocument()
    expect(screen.getByText('Error: Escribe un entero de 1 o más.')).toBeInTheDocument()
    expect(screen.getByText('Error: Escribe el motivo del ajuste.')).toBeInTheDocument()
    expect(api.solicitudes.some((s) => s.metodo === 'POST')).toBe(false)
  })
})

describe('movimientos', () => {
  it('lista el más reciente primero con tipo, signo, usuario y motivo', async () => {
    renderizarApp('/inventario/movimientos')
    await screen.findByRole('row', { name: /Venta #92/ })
    const filas = screen.getAllByRole('row')
    expect(filas[1]).toHaveTextContent('Ajuste por daño')
    expect(filas[1]).toHaveTextContent('−3 (sale)')
    expect(filas[1]).toHaveTextContent('Ana Pérez')
    expect(filas[1]).toHaveTextContent('11/12/2026, 10:15 a. m.')
    expect(screen.getByRole('row', { name: /Inventario inicial/ })).toHaveTextContent('+8 (entra)')
  })

  it('filtra por tipo con los parámetros de la API', async () => {
    const { usuario, api } = renderizarApp('/inventario/movimientos')
    await screen.findByRole('row', { name: /Venta #92/ })
    await usuario.selectOptions(screen.getByLabelText('Tipo de movimiento'), 'Venta')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    await waitFor(() => expect(screen.queryByRole('row', { name: /Inventario inicial/ })).not.toBeInTheDocument())
    expect(api.solicitudes.filter((s) => s.ruta === '/inventario/movimientos').at(-1).consulta).toMatchObject({ tipo: 'venta' })
  })

  it('no hay campo para escribir el número de usuario', async () => {
    renderizarApp('/inventario/movimientos')
    await screen.findByRole('row', { name: /Venta #92/ })
    expect(screen.queryByLabelText(/usuario/i)).not.toBeInTheDocument()
  })

  it('el nombre del usuario en cada fila filtra por esa persona y se puede quitar', async () => {
    const { usuario, api } = renderizarApp('/inventario/movimientos')
    await usuario.click(await screen.findByRole('button', { name: 'Ver solo los movimientos de Luis Mora' }))
    expect(await screen.findByText('Solo movimientos de Luis Mora.')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('row', { name: /Inventario inicial/ })).not.toBeInTheDocument())
    expect(api.solicitudes.filter((s) => s.ruta === '/inventario/movimientos').at(-1).consulta).toMatchObject({ usuario_id: '2' })
    await usuario.click(screen.getByRole('button', { name: 'Quitar este filtro' }))
    expect(await screen.findByRole('row', { name: /Inventario inicial/ })).toBeInTheDocument()
    expect(screen.queryByText(/Solo movimientos de/)).not.toBeInTheDocument()
  })

  it('con usuario_id en la URL el aviso se muestra aunque no se venga de un clic', async () => {
    renderizarApp('/inventario/movimientos?usuario_id=1')
    expect(await screen.findByText('Solo movimientos de Ana Pérez.')).toBeInTheDocument()
  })

  it('muestra el stock actual de la variante filtrada', async () => {
    renderizarApp('/inventario/movimientos?variante_id=15')
    expect(await screen.findByText(/Variante JEAN-32-NEG/)).toHaveTextContent('stock actual 3')
  })

  it('sin movimientos muestra el estado vacío con los filtros', async () => {
    const { usuario } = renderizarApp('/inventario/movimientos?tipo=devolucion')
    expect(await screen.findByRole('heading', { name: 'No hay movimientos con esos filtros' })).toBeInTheDocument()
    await usuario.click(within(screen.getByRole('main')).getAllByRole('button', { name: 'Quitar filtros' }).at(-1))
    expect(await screen.findByRole('row', { name: /Venta #92/ })).toBeInTheDocument()
  })

  it('fechas invertidas: error de la API en el campo Hasta', async () => {
    renderizarApp('/inventario/movimientos?desde=2026-12-10&hasta=2026-12-01')
    await waitFor(() => expect(screen.getByLabelText('Hasta')).toHaveAttribute('aria-invalid', 'true'))
  })
})
