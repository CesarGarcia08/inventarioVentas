import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const CALCULAR = /^\/ventas\/calcular$/
const VENTAS = /^\/ventas$/
const totalesDe = () => within(screen.getByLabelText('Totales de la venta'))
const pedidas = (api, metodo, patron) => api.solicitudes.filter((s) => s.metodo === metodo && patron.test(s.ruta))

async function buscar(usuario, texto) {
  const campo = await screen.findByLabelText('SKU o nombre')
  await usuario.clear(campo)
  await usuario.type(campo, texto)
}
async function agregar(usuario, texto, boton) {
  await buscar(usuario, texto)
  await usuario.click(await screen.findByRole('button', { name: boton }))
}
const CAMISETA_M = 'Agregar Camiseta básica M azul (CAM-M-AZU)'
const JEAN_32 = 'Agregar Jean slim 32 negro (JEAN-32-NEG)'

describe('nueva venta', () => {
  it('arma el carrito, muestra los totales del backend y registra la venta', async () => {
    const { usuario, api } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await agregar(usuario, 'camiseta', CAMISETA_M)
    await usuario.click(await screen.findByRole('button', { name: CAMISETA_M })) // la segunda unidad
    await waitFor(() => expect(screen.getByLabelText('Unidades de Camiseta básica M azul')).toHaveValue('2'))
    await buscar(usuario, 'jean-32-neg{Enter}') // un SKU exacto con Enter se agrega solo
    await screen.findByLabelText('Unidades de Jean slim 32 negro')

    // Ejemplo A de RN-12: los números salen de la API, la pantalla no suma nada.
    await waitFor(() => expect(totalesDe().getByText('B/. 87.21')).toBeInTheDocument())
    expect(totalesDe().getByText('B/. 85.50')).toBeInTheDocument()
    expect(totalesDe().getByText('−B/. 4.00')).toBeInTheDocument()
    expect(totalesDe().getByText('B/. 81.50')).toBeInTheDocument()
    expect(totalesDe().getByText('B/. 5.71')).toBeInTheDocument()
    expect(screen.getByText('Camisetas 10 %: −B/. 4.00')).toBeInTheDocument()

    const cuerpoCalculo = pedidas(api, 'POST', CALCULAR).at(-1).cuerpo
    expect(cuerpoCalculo).toEqual({ articulos: [{ variante_id: 12, cantidad: 2 }, { variante_id: 15, cantidad: 1 }], notas: null })

    await usuario.type(screen.getByLabelText('Nota de la venta (opcional)'), '  Cliente frecuente ')
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    expect(await screen.findByRole('heading', { name: 'Venta #102', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Venta registrada')).toBeInTheDocument()
    expect(pedidas(api, 'POST', VENTAS)).toHaveLength(1)
    expect(pedidas(api, 'POST', VENTAS)[0].cuerpo).toEqual({ articulos: [{ variante_id: 12, cantidad: 2 }, { variante_id: 15, cantidad: 1 }], notas: 'Cliente frecuente' })
    expect(api.datos.variantes.find((v) => v.id === 12).stock).toBe(4)
    expect(sessionStorage.getItem('percha.borrador.venta.2')).toBeNull() // el carrito ya no se conserva
  })

  it('no ofrece agregar una prenda agotada', async () => {
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await buscar(usuario, 'JEAN-34')
    const boton = await screen.findByRole('button', { name: /JEAN-34-NEG\): sin stock/ })
    expect(boton).toBeDisabled()
  })

  it('una búsqueda sin resultados lo dice', async () => {
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await buscar(usuario, 'zzz')
    expect(await screen.findByText(/No hay prendas con «zzz»/)).toBeInTheDocument()
  })

  it('una respuesta vieja de calcular no se muestra ni deja confirmar con totales desactualizados', async () => {
    const api = crearApiFalsa()
    api.demorar('POST', CALCULAR, [500, 0]) // la primera tarda; la segunda llega antes
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await usuario.click(screen.getByRole('button', { name: 'Agregar una unidad de Camiseta básica M azul' }))
    // Con 2 unidades: total 38.52. Con 1 unidad sería 19.26.
    await waitFor(() => expect(totalesDe().getByText('B/. 38.52')).toBeInTheDocument())
    await new Promise((r) => setTimeout(r, 700)) // llega la respuesta vieja (1 unidad)
    expect(totalesDe().getByText('B/. 38.52')).toBeInTheDocument()
    expect(screen.queryByText('B/. 19.26')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled()
  })

  it('mientras se recalculan los totales no se puede confirmar', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.demorar('POST', CALCULAR, [400])
    await usuario.click(screen.getByRole('button', { name: 'Agregar una unidad de Camiseta básica M azul' }))
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(screen.queryByLabelText('Totales de la venta')).not.toBeInTheDocument()
    expect(screen.getByText('Calculando totales…')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled(), { timeout: 2000 })
  })

  it('el doble clic en confirmar registra una sola venta', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.demorar('POST', VENTAS, [300])
    await usuario.dblClick(screen.getByRole('button', { name: 'Confirmar venta' }))
    expect(await screen.findByRole('heading', { name: 'Venta #102', level: 1 })).toBeInTheDocument()
    expect(pedidas(api, 'POST', VENTAS)).toHaveLength(1)
    expect(api.datos.ventas).toHaveLength(3)
  })

  it('sin stock suficiente dice qué prenda falta y no deja confirmar; al corregir la cantidad, sí', async () => {
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await agregar(usuario, 'JEAN-32-NEG', JEAN_32)
    const cantidad = await screen.findByLabelText('Unidades de Jean slim 32 negro')
    await usuario.clear(cantidad)
    await usuario.type(cantidad, '5')
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('Falta stock para esta venta')
    expect(aviso).toHaveTextContent('Jean slim 32 negro (JEAN-32-NEG): pediste 5 y solo hay 3 unidades.')
    expect(cantidad).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText('Error: Solo hay 3.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(screen.queryByLabelText('Totales de la venta')).not.toBeInTheDocument()
    await usuario.clear(cantidad)
    await usuario.type(cantidad, '3')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('si el stock se agota justo al confirmar, el 409 se explica y se actualizan los totales', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'JEAN-32-NEG', JEAN_32)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.forzar('POST', VENTAS, api.error(409, 'STOCK_INSUFICIENTE', 'No hay stock suficiente.', [{ variante_id: 15, sku: 'JEAN-32-NEG', solicitado: 1, disponible: 0 }]), 1)
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('Jean slim 32 negro (JEAN-32-NEG): pediste 1 y ya no hay unidades.')
    expect(aviso).toHaveFocus()
    expect(pedidas(api, 'POST', CALCULAR).length).toBeGreaterThanOrEqual(2) // volvió a pedir los totales
    expect(api.datos.ventas).toHaveLength(2)
  })

  it('una prenda de un producto inactivo se nombra y se puede quitar del carrito', async () => {
    const api = crearApiFalsa()
    api.datos.variantes.push({ id: 40, sku: 'GOR-U-GRI', producto_id: 5, talla: 'Única', color: 'gris', stock: 4, stock_minimo: 1 })
    const lineas = [
      { variante_id: 40, cantidad: '1', sku: 'GOR-U-GRI', producto: 'Gorra de lana', talla: 'Única', color: 'gris', categoria: 'Accesorios' },
      { variante_id: 12, cantidad: '1', sku: 'CAM-M-AZU', producto: 'Camiseta básica', talla: 'M', color: 'azul', categoria: 'Camisetas' },
    ]
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api, almacen: { 'percha.borrador.venta.2': { lineas, notas: '' } } })
    expect(await screen.findByText('Tu carrito sigue aquí')).toBeInTheDocument()
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('Hay prendas que ya no se venden')
    expect(aviso).toHaveTextContent('Gorra de lana Única gris (GOR-U-GRI) ya no está a la venta.')
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'Quitar estas prendas del carrito' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    expect(screen.queryByText(/Gorra de lana/)).not.toBeInTheDocument()
  })

  it('si se corta la conexión al confirmar avisa que la venta pudo guardarse y obliga a revisar antes de reintentar', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.perderRespuesta('POST', VENTAS)
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No sabemos si la venta se guardó')
    // La venta sí se guardó (la respuesta se perdió) y aparece entre las recientes.
    expect(await within(aviso).findByText(/Venta #102,/)).toHaveTextContent('Luis Mora')
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(pedidas(api, 'POST', VENTAS)).toHaveLength(1)

    await usuario.click(screen.getByRole('button', { name: 'Sí aparece: vaciar el carrito' }))
    expect(screen.getByText(/Todavía no agregaste prendas/)).toBeInTheDocument()
    expect(screen.queryByText('No sabemos si la venta se guardó')).not.toBeInTheDocument()
  })

  it('tras revisar la lista se puede confirmar de nuevo', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.forzar('POST', VENTAS, 'caida', 1) // esta vez la venta no llegó a guardarse
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    await screen.findByText('No sabemos si la venta se guardó')
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'No aparece: confirmar de nuevo' }))
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    expect(await screen.findByRole('heading', { name: 'Venta #102', level: 1 })).toBeInTheDocument()
    expect(api.datos.ventas).toHaveLength(3)
  })

  it('con la sesión vencida al confirmar, el carrito se conserva al volver a iniciar sesión', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    api.forzar('POST', VENTAS, api.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'), 1)
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(screen.getByText(/Tu sesión venció/)).toBeInTheDocument()

    await usuario.type(screen.getByLabelText('Correo electrónico'), 'vendedor@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-2')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Nueva venta', level: 1 })).toBeInTheDocument()
    expect(await screen.findByLabelText('Unidades de Camiseta básica M azul')).toHaveValue('1')
    expect(screen.getByText('Tu carrito sigue aquí')).toBeInTheDocument()
    expect(api.datos.ventas).toHaveLength(2) // no se registró nada
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
  })

  it('una cantidad que no es un entero se marca y no se pide calcular', async () => {
    const { usuario, api } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await agregar(usuario, 'CAM-M-AZU', CAMISETA_M)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    const antes = pedidas(api, 'POST', CALCULAR).length
    await usuario.clear(screen.getByLabelText('Unidades de Camiseta básica M azul'))
    expect(screen.getByText('Error: Escribe un entero de 1 o más.')).toBeInTheDocument()
    expect(screen.getByText('Corrige las cantidades para ver los totales.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(pedidas(api, 'POST', CALCULAR)).toHaveLength(antes)
  })

  it('el vendedor no recibe costos en las respuestas de venta y el administrador sí', async () => {
    const { usuario, api } = renderizarApp('/ventas/nueva', { rol: 'vendedor' })
    await agregar(usuario, 'JEAN-32-NEG', JEAN_32)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    await screen.findByRole('heading', { name: 'Venta #102', level: 1 })
    const venta = api.responder({ metodo: 'GET', ruta: '/ventas/102', token: 'token-vendedor' }).cuerpo
    expect(JSON.stringify(venta)).not.toMatch(/costo_unitario|descuento_limitado|precio_costo/)
    const admin = api.responder({ metodo: 'GET', ruta: '/ventas/102', token: 'token-admin' }).cuerpo
    expect(admin.articulos[0]).toHaveProperty('costo_unitario')
  })
})
