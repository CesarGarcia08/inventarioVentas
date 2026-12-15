import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const DEVOLUCIONES = /^\/devoluciones$/
const pedidas = (api, metodo, patron) => api.solicitudes.filter((s) => s.metodo === metodo && patron.test(s.ruta))

describe('lista y detalle de ventas', () => {
  it('la lista muestra la más reciente primero con los totales de la API y filtra por fechas', async () => {
    const { usuario, api } = renderizarApp('/ventas', { rol: 'vendedor' })
    await screen.findByRole('row', { name: /#101/ })
    const filas = screen.getAllByRole('row')
    expect(filas[1]).toHaveTextContent('#101')
    expect(filas[1]).toHaveTextContent('Luis Mora')
    expect(filas[1]).toHaveTextContent('B/. 87.21')
    expect(filas[2]).toHaveTextContent('B/. 48.69')
    await usuario.type(screen.getByLabelText('Desde'), '2026-12-15')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    expect(await screen.findByText('No hay ventas con esas fechas')).toBeInTheDocument()
    expect(api.solicitudes.filter((s) => s.ruta === '/ventas').at(-1).consulta.desde).toBe('2026-12-15')
  })

  it('un rango de fechas invertido muestra el error de la API en el campo', async () => {
    const { usuario } = renderizarApp('/ventas')
    await screen.findByRole('row', { name: /#101/ })
    await usuario.type(screen.getByLabelText('Desde'), '2026-12-20')
    await usuario.type(screen.getByLabelText('Hasta'), '2026-12-10')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    expect(await screen.findByText('Error: No puede ser anterior a desde.')).toBeInTheDocument()
  })

  it('el detalle de la venta 101 muestra promoción, devueltas, totales y devoluciones, sin costos', async () => {
    renderizarApp('/ventas/101', { rol: 'vendedor' })
    expect(await screen.findByRole('heading', { name: 'Venta #101', level: 1 })).toBeInTheDocument()
    const fila = screen.getByRole('row', { name: /Camiseta básica/ })
    expect(fila).toHaveTextContent('Camisetas 10 % (10.00 %)')
    expect(fila).toHaveTextContent('−B/. 4.00')
    expect(fila).toHaveTextContent('B/. 36.00')
    expect(within(screen.getByLabelText('Totales de la venta')).getByText('B/. 87.21')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: '#7' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Registrar devolución' })).toBeInTheDocument()
    expect(screen.queryByText(/costo/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Venta registrada/)).not.toBeInTheDocument()
  })

  it('una venta inexistente da un error claro', async () => {
    renderizarApp('/ventas/999')
    expect(await screen.findByRole('alert')).toHaveTextContent('La venta n.º 999 no existe o ya no está disponible.')
  })

  it('el administrador ve la marca de descuento limitado al costo; el vendedor nunca recibe esa clave', async () => {
    const api = crearApiFalsa()
    // Ejemplo C de RN-12: precio 25.00, costo 18.00, promoción 40 %.
    api.datos.productos.find((p) => p.nombre === 'Camiseta básica').precio_venta = '25.00'
    api.datos.productos.find((p) => p.nombre === 'Camiseta básica').precio_costo = '18.00'
    api.datos.promociones.find((p) => p.id === 4).descuento_pct = '40.00'
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'administrador', api })
    await usuario.type(await screen.findByLabelText('SKU o nombre'), 'CAM-M-AZU{Enter}')
    await usuario.clear(await screen.findByLabelText('Unidades de Camiseta básica M azul'))
    await usuario.type(screen.getByLabelText('Unidades de Camiseta básica M azul'), '2')
    expect(await screen.findByText('Descuento limitado al costo')).toBeInTheDocument()
    expect(within(screen.getByLabelText('Totales de la venta')).getByText('B/. 38.52')).toBeInTheDocument()
  })
})

describe('devoluciones', () => {
  async function abrirDevolucion(rol = 'vendedor', api) {
    const r = renderizarApp('/ventas/101/devolver', { rol, api })
    await screen.findByRole('heading', { name: 'Devolución de la venta #101', level: 1 })
    return r
  }

  it('muestra lo que queda por devolver y registra el resto con el reembolso de la API (ejemplo B)', async () => {
    const { usuario, api } = await abrirDevolucion()
    const camiseta = screen.getByRole('row', { name: /Camiseta básica/ })
    expect(camiseta).toHaveTextContent('2') // vendidas
    expect(within(camiseta).getAllByRole('cell').map((c) => c.textContent)).toEqual(['2', '1', '1', ''])
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Jean slim 32 negro/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), ' Cambio de talla ')
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    expect(await screen.findByRole('heading', { name: 'Devolución #8', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Devolución registrada')).toBeInTheDocument()
    const reembolso = within(screen.getByLabelText('Reembolso'))
    expect(reembolso.getByText('B/. 63.50')).toBeInTheDocument()
    expect(reembolso.getByText('B/. 4.45')).toBeInTheDocument()
    expect(reembolso.getByText('B/. 67.95')).toBeInTheDocument()
    expect(pedidas(api, 'POST', DEVOLUCIONES)[0].cuerpo).toEqual({
      venta_id: 101,
      motivo: 'Cambio de talla',
      prendas_en_buen_estado: true,
      articulos: [{ detalle_venta_id: 201, cantidad: 1 }, { detalle_venta_id: 202, cantidad: 1 }],
    })
    expect(api.datos.variantes.find((v) => v.id === 15).stock).toBe(4) // volvió al stock
  })

  it('exige cantidades, motivo y la confirmación de buen estado, y lleva el foco al primer error', async () => {
    const { usuario, api } = await abrirDevolucion()
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    expect(screen.getByText('Error: Escribe cuántas unidades devuelve el cliente en al menos una prenda.')).toBeInTheDocument()
    expect(screen.getByText('Error: Escribe el motivo de la devolución.')).toBeInTheDocument()
    expect(screen.getByText('Error: Confirma que revisaste las prendas y están en buen estado.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/)).toHaveFocus() // primer campo con error
    expect(pedidas(api, 'POST', DEVOLUCIONES)).toHaveLength(0)
  })

  it('no deja pedir más de lo que queda por devolver', async () => {
    const { usuario, api } = await abrirDevolucion()
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '2')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Defecto')
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    expect(screen.getByText('Error: Solo quedan 1 por devolver.')).toBeInTheDocument()
    expect(pedidas(api, 'POST', DEVOLUCIONES)).toHaveLength(0)
  })

  it('un 409 DEVOLUCION_EXCEDE_VENDIDO nombra la prenda y ofrece actualizar las cantidades', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrirDevolucion('vendedor', api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Defecto')
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
    // Otra persona devolvió esa camiseta un momento antes.
    api.forzar('POST', DEVOLUCIONES, api.error(409, 'DEVOLUCION_EXCEDE_VENDIDO', 'La devolución supera lo vendido.', [{ detalle_venta_id: 201, vendido: 2, ya_devuelto: 2, solicitado: 1 }]), 1)
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('Camiseta básica M azul (CAM-M-AZU): se vendieron 2, ya se devolvieron 2 y pediste devolver 1. Solo quedan 0 por devolver.')
    expect(aviso).toHaveFocus()
    expect(screen.getByRole('button', { name: 'Actualizar cantidades de la venta' })).toBeInTheDocument()
    expect(api.datos.devoluciones).toHaveLength(1)
  })

  it('el doble clic registra una sola devolución', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrirDevolucion('vendedor', api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Defecto')
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
    api.demorar('POST', DEVOLUCIONES, [300])
    await usuario.dblClick(screen.getByRole('button', { name: 'Registrar devolución' }))
    expect(await screen.findByRole('heading', { name: 'Devolución #8', level: 1 })).toBeInTheDocument()
    expect(pedidas(api, 'POST', DEVOLUCIONES)).toHaveLength(1)
  })

  it('si se corta la conexión al registrar, pide revisar las devoluciones de la venta antes de repetir', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrirDevolucion('vendedor', api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Defecto')
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
    api.perderRespuesta('POST', DEVOLUCIONES)
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No sabemos si la devolución se guardó')
    expect(await within(aviso).findByText(/Devolución #8,/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'No aparece: intentar de nuevo' }))
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeEnabled()
  })

  it('una venta ya devuelta por completo no ofrece el formulario', async () => {
    const api = crearApiFalsa()
    for (const l of api.datos.ventas.find((v) => v.id === 100).lineas) l._devuelta = l.cantidad
    renderizarApp('/ventas/100/devolver', { rol: 'vendedor', api })
    expect(await screen.findByText('Esta venta ya se devolvió completa')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Registrar devolución' })).not.toBeInTheDocument()
  })

  it('la lista filtra por venta y el vacío lo explica', async () => {
    const { usuario, api } = renderizarApp('/devoluciones', { rol: 'vendedor' })
    const fila = await screen.findByRole('row', { name: /#7/ })
    expect(fila).toHaveTextContent('Venta #101')
    expect(fila).toHaveTextContent('B/. 19.26')
    await usuario.type(screen.getByLabelText('Venta n.º'), '100')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    expect(await screen.findByText('La venta #100 no tiene devoluciones')).toBeInTheDocument()
    expect(api.solicitudes.filter((s) => s.ruta === '/devoluciones').at(-1).consulta.venta_id).toBe('100')
    await usuario.clear(screen.getByLabelText('Venta n.º'))
    await usuario.type(screen.getByLabelText('Venta n.º'), 'abc')
    await usuario.click(screen.getByRole('button', { name: 'Filtrar' }))
    expect(screen.getByText('Error: Escribe el número de la venta, solo dígitos.')).toBeInTheDocument()
  })
})

describe('promociones', () => {
  it('el administrador ve todas con su estado y filtra por vigentes', async () => {
    const { usuario, api } = renderizarApp('/promociones')
    const camisetas = await screen.findByRole('row', { name: /Camisetas 10 %/ })
    expect(within(camisetas).getByText('Vigente')).toBeInTheDocument()
    expect(camisetas).toHaveTextContent('01/12/2026')
    expect(camisetas).toHaveTextContent('31/12/2026')
    expect(within(screen.getByRole('row', { name: /Liquidación de jeans/ })).getByText('Fuera de fechas')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /Fin de año/ })).getByText('Desactivada')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /Fin de año/ })).getByText('Toda la tienda')).toBeInTheDocument()
    await usuario.click(screen.getByRole('link', { name: 'Vigentes hoy' }))
    await waitFor(() => expect(screen.queryByRole('row', { name: /Liquidación de jeans/ })).not.toBeInTheDocument())
    expect(api.solicitudes.filter((s) => s.ruta === '/promociones').at(-1).consulta.vigente).toBe('true')
  })

  it('desactiva y vuelve a activar una promoción', async () => {
    const { usuario, api } = renderizarApp('/promociones')
    await usuario.click(await screen.findByRole('button', { name: 'Desactivar Camisetas 10 %' }))
    expect(await screen.findByText('Promoción «Camisetas 10 %» desactivada.')).toBeInTheDocument()
    expect(api.datos.promociones.find((p) => p.id === 4).activa).toBe(false)
    expect(within(await screen.findByRole('row', { name: /Camisetas 10 %/ })).getByText('Desactivada')).toBeInTheDocument()
    await usuario.click(screen.getByRole('button', { name: 'Activar Camisetas 10 %' }))
    expect(await screen.findByText('Promoción «Camisetas 10 %» activada.')).toBeInTheDocument()
    expect(pedidas(api, 'PATCH', /^\/promociones\/4$/).map((s) => s.cuerpo)).toEqual([{ activa: false }, { activa: true }])
  })

  it('crea una promoción de categoría y muestra el error de fechas de la API en el campo', async () => {
    const { usuario, api } = renderizarApp('/promociones/nueva')
    await usuario.type(await screen.findByLabelText(/Nombre/), 'Jeans de enero')
    await usuario.type(screen.getByLabelText(/Descuento/), '12.5')
    await usuario.type(screen.getByLabelText(/Primer día/), '2027-01-10')
    await usuario.type(screen.getByLabelText(/Último día/), '2027-01-05')
    await usuario.selectOptions(screen.getByLabelText('Aplica a'), 'Jeans')
    await usuario.click(screen.getByRole('button', { name: 'Crear promoción' }))
    expect(await screen.findByText('Error: No puede ser anterior a la fecha de inicio.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Último día/)).toHaveFocus()
    await usuario.clear(screen.getByLabelText(/Último día/))
    await usuario.type(screen.getByLabelText(/Último día/), '2027-01-31')
    await usuario.click(screen.getByRole('button', { name: 'Crear promoción' }))
    expect(await screen.findByText(/Promoción creada/)).toBeInTheDocument()
    expect(pedidas(api, 'POST', /^\/promociones$/).at(-1).cuerpo).toEqual({
      nombre: 'Jeans de enero', descuento_pct: '12.5', fecha_inicio: '2027-01-10', fecha_fin: '2027-01-31', categoria_id: 6,
    })
    expect(await screen.findByRole('row', { name: /Jeans de enero/ })).toHaveTextContent('Jeans')
  })

  it('una promoción de toda la tienda se crea sin categoria_id', async () => {
    const { usuario, api } = renderizarApp('/promociones/nueva')
    await usuario.type(await screen.findByLabelText(/Nombre/), 'Fin de temporada')
    await usuario.type(screen.getByLabelText(/Descuento/), '20')
    await usuario.type(screen.getByLabelText(/Primer día/), '2027-02-01')
    await usuario.type(screen.getByLabelText(/Último día/), '2027-02-01')
    await usuario.click(screen.getByRole('button', { name: 'Crear promoción' }))
    await screen.findByText(/Promoción creada/)
    expect(pedidas(api, 'POST', /^\/promociones$/).at(-1).cuerpo).not.toHaveProperty('categoria_id')
  })

  it('pide los datos obligatorios y rechaza un porcentaje fuera de rango con el error de la API', async () => {
    const { usuario } = renderizarApp('/promociones/nueva')
    await usuario.click(await screen.findByRole('button', { name: 'Crear promoción' }))
    expect(screen.getByText('Error: Escribe el nombre de la promoción.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Nombre/)).toHaveFocus()
    await usuario.type(screen.getByLabelText(/Nombre/), 'Rebaja')
    await usuario.type(screen.getByLabelText(/Descuento/), '150')
    await usuario.type(screen.getByLabelText(/Primer día/), '2027-02-01')
    await usuario.type(screen.getByLabelText(/Último día/), '2027-02-02')
    await usuario.click(screen.getByRole('button', { name: 'Crear promoción' }))
    expect(await screen.findByText(/Error: Debe ser mayor que 0 y como máximo 100/)).toBeInTheDocument()
  })

  it('edita enviando solo lo que cambió y avisa si no hay cambios', async () => {
    const { usuario, api } = renderizarApp('/promociones/4/editar')
    expect(await screen.findByLabelText(/Nombre/)).toHaveValue('Camisetas 10 %')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('No hay cambios que guardar.')).toBeInTheDocument()
    expect(pedidas(api, 'PATCH', /^\/promociones\/4$/)).toHaveLength(0)
    await usuario.clear(screen.getByLabelText(/Descuento/))
    await usuario.type(screen.getByLabelText(/Descuento/), '15')
    await usuario.selectOptions(screen.getByLabelText('Aplica a'), 'Toda la tienda (temporada)')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    expect(pedidas(api, 'PATCH', /^\/promociones\/4$/)[0].cuerpo).toEqual({ descuento_pct: '15', categoria_id: null })
    expect(api.datos.promociones.find((p) => p.id === 4).categoria_id).toBeNull()
  })

  it('una promoción inexistente da un error claro', async () => {
    renderizarApp('/promociones/999/editar')
    expect(await screen.findByRole('alert')).toHaveTextContent('La promoción n.º 999 no existe o ya no está disponible.')
  })

  it('el vendedor solo ve las vigentes, sin acciones de administración', async () => {
    const { api } = renderizarApp('/promociones', { rol: 'vendedor' })
    expect(await screen.findByRole('heading', { name: 'Promociones vigentes', level: 1 })).toBeInTheDocument()
    expect(await screen.findByRole('row', { name: /Camisetas 10 %/ })).toHaveTextContent('Camisetas')
    expect(screen.queryByText('Liquidación de jeans')).not.toBeInTheDocument()
    expect(screen.queryByText('Fin de año en toda la tienda')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Nueva promoción|Editar/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Desactivar|Activar/ })).not.toBeInTheDocument()
    expect(api.solicitudes.map((s) => s.ruta)).not.toContain('/promociones')
  })

  it('sin promociones vigentes el vendedor lo ve explicado', async () => {
    const api = crearApiFalsa()
    api.datos.promociones.find((p) => p.id === 4).activa = false
    renderizarApp('/promociones', { rol: 'vendedor', api })
    expect(await screen.findByText('Hoy no hay promociones vigentes')).toBeInTheDocument()
  })
})
