import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const RANGO = '?desde=2026-12-08&hasta=2026-12-15'
const consultaApi = (api, ruta, consulta) => api.responder({ metodo: 'GET', ruta, consulta, token: 'token-admin' }).cuerpo
const pedidas = (api, ruta) => api.solicitudes.filter((s) => s.ruta === ruta)
const abrir = async (ruta, opciones) => {
  const app = renderizarApp(ruta, opciones)
  await screen.findByLabelText('Totales del período')
  return app
}

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('Reportes: ventas por día', () => {
  it('los totales son los de la API, no una suma hecha en pantalla', async () => {
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/ventas-por-dia', { desde: '2026-12-08', hasta: '2026-12-15' })
    // Totales que NO coinciden con la suma de los días: si la pantalla sumara, mostraría otra cosa.
    api.forzar('GET', /^\/reportes\/ventas-por-dia$/, { estado: 200, cuerpo: { ...real, totales: { num_ventas: 99, ventas_total: '1111.11', devoluciones_total: '22.22', neto: '1088.89' } } })
    renderizarApp(`/reportes${RANGO}`, { api })
    const totales = within(await screen.findByLabelText('Totales del período'))
    expect(totales.getByText('B/. 1111.11')).toBeInTheDocument()
    expect(totales.getByText('B/. 22.22')).toBeInTheDocument()
    expect(totales.getByText('B/. 1088.89')).toBeInTheDocument()
    expect(totales.getByText('99')).toBeInTheDocument()
  })

  it('muestra los valores exactos de la API en cifras y en la tabla alternativa', async () => {
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/ventas-por-dia', { desde: '2026-12-08', hasta: '2026-12-15' })
    await abrir(`/reportes${RANGO}`, { api })
    const totales = within(screen.getByLabelText('Totales del período'))
    expect(totales.getByText(`B/. ${real.totales.ventas_total}`)).toBeInTheDocument()
    expect(totales.getByText(`B/. ${real.totales.devoluciones_total}`)).toBeInTheDocument()
    expect(totales.getByText(`B/. ${real.totales.neto}`)).toBeInTheDocument()
    expect(totales.getByText(String(real.totales.num_ventas))).toBeInTheDocument()
    const tabla = screen.getByRole('region', { name: 'Ventas por día, en tabla' })
    for (const d of real.dias) {
      const fila = within(tabla).getByRole('row', { name: new RegExp(`${d.fecha.slice(8)}/12/2026`) })
      expect(fila).toHaveTextContent(`B/. ${d.ventas_total}`)
      expect(fila).toHaveTextContent(`B/. ${d.devoluciones_total}`)
      expect(fila).toHaveTextContent(`B/. ${d.neto}`)
    }
    expect(screen.getAllByText('Ver datos en tabla').length).toBeGreaterThan(0)
    expect(pedidas(api, '/reportes/ventas-por-dia')[0].consulta).toEqual({ desde: '2026-12-08', hasta: '2026-12-15' })
  })

  it('un neto negativo se dibuja bajo la línea del cero, con rayas, y se explica con texto', async () => {
    await abrir('/reportes?desde=2026-12-15&hasta=2026-12-15')
    const container = document.body
    const totales = within(screen.getByLabelText('Totales del período'))
    expect(totales.getByText('B/. -19.26')).toBeInTheDocument()
    expect(totales.getByText('Se devolvió más de lo que se vendió')).toBeInTheDocument()
    expect(container.querySelector('.grafico-cero')).not.toBeNull()
    const barra = container.querySelector('.grafico-barra.negativa')
    expect(barra).not.toBeNull()
    expect(screen.getByText(/Peor día: 15\/12\/2026, neto B\/\. -19\.26/)).toBeInTheDocument()
  })

  it('con un solo día hay una sola barra', async () => {
    await abrir('/reportes?desde=2026-12-13&hasta=2026-12-13')
    expect(document.querySelectorAll('.grafico-dia')).toHaveLength(1)
    expect(document.querySelectorAll('.grafico-barra')).toHaveLength(1)
  })

  it('un rango máximo de 366 días se dibuja completo', async () => {
    await abrir('/reportes?desde=2026-01-01&hasta=2027-01-01')
    const container = document.body
    expect(container.querySelectorAll('.grafico-dia')).toHaveLength(366)
    expect(container.querySelector('.grafico-barras.denso')).not.toBeNull()
    expect(within(screen.getByRole('region', { name: 'Ventas por día, en tabla' })).getAllByRole('row')).toHaveLength(367)
  })

  it('un rango de más de 366 días da el 422 en el campo Hasta', async () => {
    renderizarApp('/reportes?desde=2026-01-01&hasta=2027-01-02')
    expect(await screen.findByText('Error: El rango no puede pasar de 366 días.')).toBeInTheDocument()
    expect(screen.getByLabelText('Hasta')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Hasta')).toHaveAccessibleDescription(/366 días/)
  })

  it('sin ventas ni devoluciones muestra un estado vacío útil', async () => {
    await abrir('/reportes?desde=2026-01-01&hasta=2026-01-03')
    expect(screen.getByText('Sin ventas ni devoluciones en este período')).toBeInTheDocument()
    expect(await screen.findByText('Nada vendido en este período')).toBeInTheDocument()
  })

  it('por defecto va del día 1 del mes a hoy en Panamá, no en la zona del equipo', async () => {
    // 02:00 UTC del 15 de diciembre son las 21:00 del 14 en Panamá.
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-15T02:00:00Z'))
    const api = crearApiFalsa()
    renderizarApp('/reportes', { api })
    await screen.findByLabelText('Totales del período')
    expect(pedidas(api, '/reportes/ventas-por-dia')[0].consulta).toEqual({ desde: '2026-12-01', hasta: '2026-12-14' })
    expect(pedidas(api, '/reportes/mas-vendidos')[0].consulta).toMatchObject({ desde: '2026-12-01', hasta: '2026-12-14' })
    expect(screen.getByLabelText('Desde')).toHaveValue('2026-12-01')
    expect(screen.getByLabelText('Hasta')).toHaveValue('2026-12-14')
    expect(screen.getByRole('link', { name: 'Este mes' })).toHaveAttribute('aria-current', 'true')
  })

  it('los accesos rápidos cambian el rango y quedan en la URL', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-14T17:00:00Z'))
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/reportes', { api })
    await screen.findByLabelText('Totales del período')
    await usuario.click(screen.getByRole('link', { name: 'Últimos 7 días' }))
    await waitFor(() => expect(pedidas(api, '/reportes/ventas-por-dia').at(-1).consulta).toEqual({ desde: '2026-12-08', hasta: '2026-12-14' }))
    await usuario.click(screen.getByRole('link', { name: 'Mes pasado' }))
    await waitFor(() => expect(pedidas(api, '/reportes/ventas-por-dia').at(-1).consulta).toEqual({ desde: '2026-11-01', hasta: '2026-11-30' }))
    expect(screen.getByLabelText('Desde')).toHaveValue('2026-11-01')
    await usuario.click(screen.getByRole('link', { name: 'Hoy' }))
    await waitFor(() => expect(pedidas(api, '/reportes/ventas-por-dia').at(-1).consulta).toEqual({ desde: '2026-12-14', hasta: '2026-12-14' }))
  })

  it('el formulario de fechas filtra y conserva lo demás', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp(`/reportes${RANGO}&agrupar=talla`, { api })
    await screen.findByLabelText('Totales del período')
    const desde = screen.getByLabelText('Desde')
    await usuario.clear(desde)
    await usuario.type(desde, '2026-12-10')
    await usuario.click(screen.getByRole('button', { name: 'Ver período' }))
    await waitFor(() => expect(pedidas(api, '/reportes/ventas-por-dia').at(-1).consulta).toEqual({ desde: '2026-12-10', hasta: '2026-12-15' }))
    expect(pedidas(api, '/reportes/mas-vendidos').at(-1).consulta.agrupar_por).toBe('talla')
  })
})

describe('Reportes: más vendidos', () => {
  it('cambia entre producto y talla con los datos de la API', async () => {
    const api = crearApiFalsa()
    const porProducto = consultaApi(api, '/reportes/mas-vendidos', { desde: '2026-12-08', hasta: '2026-12-15' })
    const porTalla = consultaApi(api, '/reportes/mas-vendidos', { desde: '2026-12-08', hasta: '2026-12-15', agrupar_por: 'talla' })
    const { usuario } = await abrir(`/reportes${RANGO}`, { api })
    const lista = await screen.findByRole('list', { name: 'Unidades netas por producto' })
    expect(within(lista).getAllByRole('listitem')).toHaveLength(porProducto.items.length)
    expect(within(lista).getAllByRole('listitem')[0]).toHaveTextContent(porProducto.items[0].clave)
    expect(within(lista).getAllByRole('listitem')[0]).toHaveTextContent(`${porProducto.items[0].unidades} unidades`)
    expect(screen.getByRole('link', { name: 'Por producto' })).toHaveAttribute('aria-current', 'true')

    await usuario.click(screen.getByRole('link', { name: 'Por talla' }))
    const tallas = await screen.findByRole('list', { name: 'Unidades netas por talla' })
    expect(within(tallas).getAllByRole('listitem')).toHaveLength(porTalla.items.length)
    expect(screen.getByRole('link', { name: 'Por talla' })).toHaveAttribute('aria-current', 'true')
    const tabla = screen.getByRole('region', { name: 'Más vendidos por talla' })
    for (const [n, i] of porTalla.items.entries()) {
      const fila = within(tabla).getAllByRole('row')[n + 1]
      expect(fila).toHaveTextContent(i.clave)
      expect(fila).toHaveTextContent(String(i.unidades))
    }
    expect(pedidas(api, '/reportes/mas-vendidos').at(-1).consulta.agrupar_por).toBe('talla')
  })

  it('filtra por categoría y lo dice', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(`/reportes${RANGO}`, { api })
    await screen.findByRole('option', { name: 'Jeans' })
    await usuario.selectOptions(screen.getByLabelText('Categoría'), 'Jeans')
    await screen.findByText('Categoría:', { exact: false, selector: 'p' })
    expect(pedidas(api, '/reportes/mas-vendidos').at(-1).consulta.categoria_id).toBe('6')
    const lista = await screen.findByRole('list', { name: 'Unidades netas por producto' })
    expect(within(lista).getAllByRole('listitem')).toHaveLength(1)
    expect(within(lista).getByText('Jean slim')).toBeInTheDocument()
  })

  it('dos productos con el mismo nombre son dos filas (key por producto_id)', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/mas-vendidos$/, {
      estado: 200,
      cuerpo: { agrupar_por: 'producto', desde: '2026-12-08', hasta: '2026-12-15', categoria: null, items: [{ clave: 'Jean slim', producto_id: 7, unidades: 9 }, { clave: 'Jean slim', producto_id: 12, unidades: 4 }] },
    })
    renderizarApp(`/reportes${RANGO}`, { api })
    const lista = await screen.findByRole('list', { name: 'Unidades netas por producto' })
    expect(within(lista).getAllByRole('listitem')).toHaveLength(2)
    expect(within(lista).getByText('n.º 7')).toBeInTheDocument()
    expect(within(lista).getByText('n.º 12')).toBeInTheDocument()
    expect(error.mock.calls.flat().join(' ')).not.toMatch(/same key|unique "key"/)
  })

  it('una categoría que ya no existe da el 404 solo en ese bloque', async () => {
    renderizarApp(`/reportes${RANGO}&categoria=99`)
    expect(await screen.findByRole('alert')).toHaveTextContent('La categoría n.º 99 no existe o ya no está disponible.')
    expect(await screen.findByLabelText('Totales del período')).toBeInTheDocument()
  })
})

describe('Reportes: valor del inventario y errores por bloque', () => {
  it('muestra el valor actual igual al de la API y aclara que no depende de las fechas', async () => {
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/valor-inventario', {})
    await abrir(`/reportes${RANGO}`, { api })
    const valor = within(await screen.findByLabelText('Cifras del inventario'))
    expect(valor.getByText(`B/. ${real.valor_costo}`)).toBeInTheDocument()
    expect(valor.getByText(`B/. ${real.valor_venta}`)).toBeInTheDocument()
    expect(valor.getByText(String(real.unidades))).toBeInTheDocument()
    expect(valor.getByText(String(real.variantes))).toBeInTheDocument()
    expect(screen.getByText(/No cambia con las fechas/)).toBeInTheDocument()
    expect(pedidas(api, '/reportes/valor-inventario')[0].consulta).toEqual({})
  })

  it('cada bloque falla por separado y se reintenta sin tocar los demás', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/mas-vendidos$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
    const { usuario } = await abrir(`/reportes${RANGO}`, { api })
    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No se pudo cargar la información')
    expect(await screen.findByLabelText('Cifras del inventario')).toBeInTheDocument()
    expect(screen.getByLabelText('Totales del período')).toBeInTheDocument()
    const ventasAntes = pedidas(api, '/reportes/ventas-por-dia').length
    api.limpiarForzados()
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByRole('list', { name: 'Unidades netas por producto' })).toBeInTheDocument()
    expect(pedidas(api, '/reportes/ventas-por-dia')).toHaveLength(ventasAntes)
  })

  it('si falla el valor del inventario, lo demás se ve; mientras carga muestra el estado de carga', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/valor-inventario$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
    api.demorar('GET', /^\/reportes\/ventas-por-dia$/, [150])
    renderizarApp(`/reportes${RANGO}`, { api })
    expect((await screen.findAllByText('Cargando ventas por día…')).length).toBeGreaterThan(0)
    expect(await screen.findByLabelText('Totales del período')).toBeInTheDocument()
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Unidades netas por producto' })).toBeInTheDocument()
  })

  it('sin variantes el valor del inventario dice que aún no hay prendas', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/valor-inventario$/, { estado: 200, cuerpo: { valor_costo: '0.00', valor_venta: '0.00', unidades: 0, variantes: 0 } })
    renderizarApp(`/reportes${RANGO}`, { api })
    expect(await screen.findByText('Todavía no hay variantes')).toBeInTheDocument()
  })
})

describe('Reportes: ganancia', () => {
  const abrirGanancia = async (ruta = `/reportes${RANGO}`, opciones) => {
    const app = renderizarApp(ruta, opciones)
    await screen.findByLabelText('Cifras de la ganancia')
    return app
  }

  it('va después de «Ventas por día», con el texto que explica qué es y qué no incluye', async () => {
    await abrirGanancia()
    const titulos = within(screen.getByRole('heading', { level: 1, name: 'Reportes' }).closest('section')).getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(titulos).toEqual(['Ventas por día', 'Ganancia', 'Más vendidos', 'Valor del inventario'])
    expect(screen.getByText(/Lo que se vendió, sin ITBMS, menos lo que costaron esas prendas\. Ya descuenta las devoluciones\./)).toBeInTheDocument()
    expect(screen.getByText('No incluye otros gastos de la tienda ni prendas dañadas o perdidas.')).toBeInTheDocument()
  })

  it('muestra las cifras que manda la API, sin sumarlas ni restarlas en pantalla', async () => {
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/ganancia', { desde: '2026-12-08', hasta: '2026-12-15', limite: '10' })
    // Cifras que NO cuadran entre sí: si la pantalla calculara, mostraría otra cosa.
    api.forzar('GET', /^\/reportes\/ganancia$/, { estado: 200, cuerpo: { ...real, totales: { ingresos: '1111.11', costo: '222.22', ganancia: '7.77' } } })
    renderizarApp(`/reportes${RANGO}`, { api })
    const cifras = within(await screen.findByLabelText('Cifras de la ganancia'))
    expect(cifras.getByText('Ingresos sin ITBMS').nextSibling).toHaveTextContent('B/. 1111.11')
    expect(cifras.getByText('Costo de lo vendido').nextSibling).toHaveTextContent('B/. 222.22')
    expect(cifras.getByText('Ganancia').nextSibling).toHaveTextContent('B/. 7.77')
  })

  it('pide los 10 primeros del mismo período, lo dice y muestra los valores exactos en la lista y en la tabla', async () => {
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/ganancia', { desde: '2026-12-08', hasta: '2026-12-15', limite: '10' })
    expect(real.productos.length).toBeGreaterThan(1)
    await abrirGanancia(`/reportes${RANGO}`, { api })
    expect(pedidas(api, '/reportes/ganancia')[0].consulta).toEqual({ desde: '2026-12-08', hasta: '2026-12-15', limite: '10' })
    expect(screen.getByText(/Se muestran hasta 10, de mayor a menor ganancia\./)).toBeInTheDocument()
    const lista = screen.getByRole('list', { name: 'Ganancia por producto' })
    const filas = within(lista).getAllByRole('listitem')
    expect(filas).toHaveLength(real.productos.length)
    real.productos.forEach((p, n) => {
      expect(filas[n]).toHaveTextContent(p.producto)
      expect(filas[n]).toHaveTextContent(`B/. ${p.ganancia}`)
    })
    const tabla = screen.getByRole('region', { name: 'Ganancia por producto, en tabla' })
    real.productos.forEach((p, n) => {
      const fila = within(tabla).getAllByRole('row')[n + 1]
      expect(fila).toHaveTextContent(p.producto)
      expect(fila).toHaveTextContent(`B/. ${p.ingresos}`)
      expect(fila).toHaveTextContent(`B/. ${p.costo}`)
      expect(fila).toHaveTextContent(`B/. ${p.ganancia}`)
      expect(fila).toHaveTextContent(String(p.unidades))
    })
  })

  it('una ganancia negativa se ve con rayas y con la palabra «Pérdida», no solo con color', async () => {
    // El 9/12 solo hay una devolución: ingresos, costo y ganancia salen negativos.
    const api = crearApiFalsa()
    const real = consultaApi(api, '/reportes/ganancia', { desde: '2026-12-09', hasta: '2026-12-09', limite: '10' })
    expect(real.totales.ganancia.startsWith('-')).toBe(true)
    await abrirGanancia('/reportes?desde=2026-12-09&hasta=2026-12-09', { api })
    const cifras = within(screen.getByLabelText('Cifras de la ganancia'))
    expect(cifras.getByText(`B/. ${real.totales.ganancia}`)).toBeInTheDocument()
    expect(cifras.getByText('Pérdida: se devolvió más de lo que se ganó')).toBeInTheDocument()
    const lista = screen.getByRole('list', { name: 'Ganancia por producto' })
    expect(within(lista).getByText('Pérdida')).toBeInTheDocument()
    expect(lista.querySelector('.barras-h-barra.negativa')).not.toBeNull()
    expect(within(lista).getByText(`B/. ${real.productos[0].ganancia}`)).toBeInTheDocument()
  })

  it('una ganancia en cero no dibuja barra ni dice pérdida', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/ganancia$/, {
      estado: 200,
      cuerpo: { desde: '2026-12-08', hasta: '2026-12-15', totales: { ingresos: '9.00', costo: '9.00', ganancia: '0.00' }, productos: [{ producto_id: 3, producto: 'Camiseta básica', unidades: 1, ingresos: '9.00', costo: '9.00', ganancia: '0.00' }] },
    })
    renderizarApp(`/reportes${RANGO}`, { api })
    const lista = await screen.findByRole('list', { name: 'Ganancia por producto' })
    expect(lista.querySelector('.barras-h-barra')).toBeNull()
    expect(within(lista).getByText('B/. 0.00')).toBeInTheDocument()
    expect(screen.queryByText('Pérdida')).not.toBeInTheDocument()
  })

  it('un período sin movimiento muestra ceros y un estado vacío', async () => {
    await abrirGanancia('/reportes?desde=2026-01-01&hasta=2026-01-03')
    const cifras = within(screen.getByLabelText('Cifras de la ganancia'))
    expect(cifras.getAllByText('B/. 0.00')).toHaveLength(3)
    expect(screen.queryByRole('list', { name: 'Ganancia por producto' })).not.toBeInTheDocument()
    expect(screen.getByText('Sin ganancia que mostrar en este período')).toBeInTheDocument()
  })

  it('un rango de más de un año funciona: la ganancia no tiene el tope de 366 días', async () => {
    const api = crearApiFalsa()
    await abrirGanancia('/reportes?desde=2025-01-01&hasta=2026-12-15', { api })
    expect(pedidas(api, '/reportes/ganancia')[0].consulta).toMatchObject({ desde: '2025-01-01', hasta: '2026-12-15' })
    expect(screen.getByLabelText('Cifras de la ganancia')).toBeInTheDocument()
  })

  it('carga y falla por separado: si falla la ganancia, lo demás se ve y se reintenta solo ese bloque', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/ganancia$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
    const { usuario } = await abrir(`/reportes${RANGO}`, { api })
    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No se pudo cargar la información')
    expect(await screen.findByRole('list', { name: 'Unidades netas por producto' })).toBeInTheDocument()
    expect(screen.getByLabelText('Totales del período')).toBeInTheDocument()
    expect(screen.queryByLabelText('Cifras de la ganancia')).not.toBeInTheDocument()
    const ventasAntes = pedidas(api, '/reportes/ventas-por-dia').length
    api.limpiarForzados()
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByLabelText('Cifras de la ganancia')).toBeInTheDocument()
    expect(pedidas(api, '/reportes/ventas-por-dia')).toHaveLength(ventasAntes)
  })

  it('mientras carga muestra su propio estado de carga', async () => {
    const api = crearApiFalsa()
    api.demorar('GET', /^\/reportes\/ganancia$/, [150])
    renderizarApp(`/reportes${RANGO}`, { api })
    expect((await screen.findAllByText('Cargando la ganancia…')).length).toBeGreaterThan(0)
    expect(await screen.findByLabelText('Cifras de la ganancia')).toBeInTheDocument()
  })

  it('con las fechas invertidas el 422 de la ganancia llega al campo Hasta', async () => {
    renderizarApp('/reportes?desde=2026-12-15&hasta=2026-12-01')
    expect(await screen.findAllByText('Error: No puede ser anterior a desde.')).not.toHaveLength(0)
    expect(screen.getByLabelText('Hasta')).toHaveAttribute('aria-invalid', 'true')
  })

  it('(doble de prueba) la API falsa imita el 403 y el 401 del backend, que se prueban en test_reportes.py', () => {
    const api = crearApiFalsa()
    const consulta = { desde: '2026-12-01', hasta: '2026-12-02' }
    expect(api.responder({ metodo: 'GET', ruta: '/reportes/ganancia', consulta, token: 'token-vendedor' }).estado).toBe(403)
    expect(api.responder({ metodo: 'GET', ruta: '/reportes/ganancia', consulta, token: null }).estado).toBe(401)
  })
})
