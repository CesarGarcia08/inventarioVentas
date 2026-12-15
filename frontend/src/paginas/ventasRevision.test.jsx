import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'
import { borrarBorradores, leerBorradorVenta } from '../utilidades/borradores.js'

const CALCULAR = /^\/ventas\/calcular$/
const VENTAS = /^\/ventas$/
const DEVOLUCIONES = /^\/devoluciones$/
const pedidas = (api, metodo, patron) => api.solicitudes.filter((s) => s.metodo === metodo && patron.test(s.ruta))
const linea = (id, sku, producto, cantidad = '1') => ({ variante_id: id, cantidad, sku, producto, talla: 'M', color: 'azul', categoria: 'Camisetas' })
const CAMISETA = linea(12, 'CAM-M-AZU', 'Camiseta básica')
const KEY_VENTA = 'percha.borrador.venta.2'
const gastoOk = async () => waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled())

describe('resultado incierto al confirmar la venta', () => {
  it('un 504 después de guardar se trata como incierto: avisa, bloquea y muestra la venta guardada', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api, almacen: { [KEY_VENTA]: { lineas: [CAMISETA], notas: '' } } })
    await gastoOk()
    api.perderRespuesta('POST', VENTAS, 1, api.error(504, 'ERROR_INTERNO', 'El servidor tardó demasiado.'))
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No sabemos si la venta se guardó')
    expect(await within(aviso).findByText(/Venta #102,/)).toBeInTheDocument() // sí se guardó
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(pedidas(api, 'POST', VENTAS)).toHaveLength(1)
  })

  it('la marca de pendiente se escribe antes de enviar y se quita con una respuesta definitiva', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api, almacen: { [KEY_VENTA]: { lineas: [CAMISETA], notas: '' } } })
    await gastoOk()
    api.demorar('POST', VENTAS, [400])
    api.forzar('POST', VENTAS, api.error(409, 'STOCK_INSUFICIENTE', 'No hay stock suficiente.', [{ variante_id: 12, sku: 'CAM-M-AZU', solicitado: 1, disponible: 0 }]), 1)
    await usuario.click(screen.getByRole('button', { name: 'Confirmar venta' }))
    expect(leerBorradorVenta(2).pendiente).toBe(true) // en vuelo
    await screen.findByText(/ya no hay unidades/)
    expect(leerBorradorVenta(2).pendiente).toBe(false) // un 409 es definitivo
    expect(screen.queryByText('No sabemos si la venta se guardó')).not.toBeInTheDocument()
  })

  it('si la página se recarga con una venta pendiente de verificar, no deja confirmar hasta revisar', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api, almacen: { [KEY_VENTA]: { lineas: [CAMISETA], notas: '', pendiente: true } } })
    expect(await screen.findByText('No sabemos si la venta se guardó')).toBeInTheDocument()
    await screen.findByLabelText('Totales de la venta')
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'No aparece: confirmar de nuevo' }))
    expect(leerBorradorVenta(2).pendiente).toBe(false)
    await gastoOk()
  })
})

describe('borrador de la venta', () => {
  it.each([
    ['JSON dañado', '{{no es json'],
    ['una variante repetida', { lineas: [CAMISETA, CAMISETA], notas: '' }],
    ['más de 200 líneas', { lineas: Array.from({ length: 201 }, (_, i) => linea(i + 1, `S-${i}`, 'X')), notas: '' }],
    ['variante_id que no es entero', { lineas: [{ ...CAMISETA, variante_id: '12' }], notas: '' }],
    ['cantidad que no es texto', { lineas: [{ ...CAMISETA, cantidad: 3 }], notas: '' }],
    ['notas que no son texto', { lineas: [CAMISETA], notas: 7 }],
  ])('un borrador con %s se descarta sin romper la pantalla', async (_, contenido) => {
    renderizarApp('/ventas/nueva', { rol: 'vendedor', almacen: { [KEY_VENTA]: contenido } })
    expect(await screen.findByText(/Todavía no agregaste prendas/)).toBeInTheDocument()
    expect(screen.queryByText('Tu carrito sigue aquí')).not.toBeInTheDocument()
    expect(sessionStorage.getItem(KEY_VENTA)).toBeNull()
  })

  it('otro usuario no ve el carrito de alguien más', async () => {
    renderizarApp('/ventas/nueva', { rol: 'administrador', almacen: { [KEY_VENTA]: { lineas: [CAMISETA], notas: '' } } })
    expect(await screen.findByText(/Todavía no agregaste prendas/)).toBeInTheDocument()
  })

  it('al iniciar sesión se borran los carritos y marcas de otras personas y se conservan los propios', () => {
    sessionStorage.clear()
    sessionStorage.setItem('percha.borrador.venta.2', '{}')
    sessionStorage.setItem('percha.borrador.devolucion.2.101', '1')
    sessionStorage.setItem('percha.borrador.venta.1', '{}')
    sessionStorage.setItem('percha.borrador.devolucion.1.101', '1')
    borrarBorradores(1)
    expect(Object.keys(sessionStorage).sort()).toEqual(['percha.borrador.devolucion.1.101', 'percha.borrador.venta.1'])
  })
})

describe('búsqueda, calcular y límites', () => {
  it('Enter agrega el artículo aunque la búsqueda parcial tarde menos (un lector de códigos de barras no lo pierde)', async () => {
    const api = crearApiFalsa()
    api.demorar('GET', /^\/variantes$/, [700]) // la del Enter tarda; una parcial posterior llegaría antes
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api })
    await usuario.type(await screen.findByLabelText('SKU o nombre'), 'CAM-M-AZU{Enter}')
    expect(await screen.findByLabelText('Unidades de Camiseta básica M azul', {}, { timeout: 3000 })).toHaveValue('1')
    await new Promise((r) => setTimeout(r, 400))
    expect(pedidas(api, 'GET', /^\/variantes$/)).toHaveLength(1) // no hubo una segunda búsqueda
  })

  it('si calcular falla con un 500 ofrece reintentar y el carrito se conserva', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', CALCULAR, api.error(500, 'ERROR_INTERNO', 'El servidor tuvo un problema.'), 1)
    const { usuario } = renderizarApp('/ventas/nueva', { rol: 'vendedor', api, almacen: { [KEY_VENTA]: { lineas: [CAMISETA], notas: '' } } })
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No se pudieron calcular los totales')
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    await usuario.click(within(aviso).getByRole('button', { name: 'Reintentar' }))
    await gastoOk()
    expect(screen.getByLabelText('Totales de la venta')).toBeInTheDocument()
  })

  it('el carrito admite 200 prendas distintas y lo explica al pasar de ahí', async () => {
    const lineas = Array.from({ length: 200 }, (_, i) => linea(100 + i, `S-${i}`, 'Prenda'))
    const { usuario, api } = renderizarApp('/ventas/nueva', { rol: 'vendedor', almacen: { [KEY_VENTA]: { lineas, notas: '' } } })
    // 200 filas tardan en dibujarse con la máquina cargada: se espera más que el segundo por defecto.
    const espera = { timeout: 10000 }
    await usuario.type(await screen.findByLabelText('SKU o nombre', {}, espera), 'CAM-M-AZU{Enter}')
    expect(await screen.findByText('El carrito está lleno', {}, espera)).toBeInTheDocument()
    expect(screen.queryByLabelText('Unidades de Camiseta básica M azul')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar venta' })).toBeDisabled()
    expect(pedidas(api, 'POST', VENTAS)).toHaveLength(0)
  })

  it('un descuento de 0.00 se muestra como raya, no como −B/. 0.00', async () => {
    renderizarApp('/ventas/100', { rol: 'vendedor' })
    await screen.findByRole('heading', { name: 'Venta #100', level: 1 })
    const totales = within(screen.getByLabelText('Totales de la venta'))
    expect(totales.getByText('—')).toBeInTheDocument()
    expect(screen.queryByText('−B/. 0.00')).not.toBeInTheDocument()
  })
})

describe('devolución: correcciones de la revisión', () => {
  const abrir = async (api, almacen) => {
    const r = renderizarApp('/ventas/101/devolver', { rol: 'vendedor', api, almacen })
    await screen.findByRole('heading', { name: 'Devolución de la venta #101', level: 1 })
    return r
  }
  const llenar = async (usuario, { motivo = 'Defecto' } = {}) => {
    await usuario.type(screen.getByLabelText(/Motivo/), motivo)
    await usuario.click(screen.getByLabelText('Revisé las prendas y están en buen estado'))
  }

  it('"00" no envía cantidad 0: es no devolver esa prenda', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '00')
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Jean slim 32 negro/), '1')
    await llenar(usuario)
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    await screen.findByRole('heading', { name: /Devolución #8/, level: 1 })
    expect(pedidas(api, 'POST', DEVOLUCIONES)[0].cuerpo.articulos).toEqual([{ detalle_venta_id: 202, cantidad: 1 }])
  })

  it('con solo "00" pide indicar cantidades, lo anuncia y lleva el foco a la primera prenda', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '00')
    await llenar(usuario)
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Escribe cuántas unidades devuelve el cliente')
    expect(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/)).toHaveFocus()
    expect(pedidas(api, 'POST', DEVOLUCIONES)).toHaveLength(0)
  })

  it('un 504 después de guardar bloquea el botón y muestra la devolución guardada', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await llenar(usuario)
    api.perderRespuesta('POST', DEVOLUCIONES, 1, api.error(504, 'ERROR_INTERNO', 'El servidor tardó demasiado.'))
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No sabemos si la devolución se guardó')
    expect(await within(aviso).findByText(/Devolución #8,/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeDisabled()
    expect(sessionStorage.getItem('percha.borrador.devolucion.2.101')).toBe('1')
  })

  it('tras recargar con una devolución pendiente de verificar no deja registrar hasta revisar', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(api, { 'percha.borrador.devolucion.2.101': '1' })
    expect(await screen.findByText('No sabemos si la devolución se guardó')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeDisabled()
    await usuario.click(screen.getByRole('button', { name: 'No aparece: intentar de nuevo' }))
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeEnabled()
    expect(sessionStorage.getItem('percha.borrador.devolucion.2.101')).toBeNull()
  })

  it('una devolución pendiente de otra persona no bloquea a esta', async () => {
    await abrir(crearApiFalsa(), { 'percha.borrador.devolucion.1.101': '1' })
    expect(screen.queryByText('No sabemos si la devolución se guardó')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Registrar devolución' })).toBeEnabled()
  })

  it('"Actualizar cantidades" conserva el motivo escrito', async () => {
    const api = crearApiFalsa()
    const { usuario } = await abrir(api)
    await usuario.type(screen.getByLabelText(/Unidades a devolver de Camiseta básica M azul/), '1')
    await llenar(usuario, { motivo: 'Defecto de costura' })
    api.forzar('POST', DEVOLUCIONES, api.error(409, 'DEVOLUCION_EXCEDE_VENDIDO', 'La devolución supera lo vendido.', [{ detalle_venta_id: 201, vendido: 2, ya_devuelto: 2, solicitado: 1 }]), 1)
    await usuario.click(screen.getByRole('button', { name: 'Registrar devolución' }))
    await usuario.click(await screen.findByRole('button', { name: 'Actualizar cantidades de la venta' }))
    expect(await screen.findByLabelText(/Motivo/)).toHaveValue('Defecto de costura')
  })
})

describe('promociones: correcciones de la revisión', () => {
  it('abrir por URL con un listado más largo que el tope no afirma que no existe', async () => {
    const api = crearApiFalsa()
    for (let i = 0; i < 1010; i += 1) {
      api.datos.promociones.push({ id: 1000 + i, nombre: `P${i}`, descuento_pct: '5.00', fecha_inicio: '2026-12-01', fecha_fin: '2026-12-31', categoria_id: null, activa: true })
    }
    renderizarApp('/promociones/4/editar', { api })
    const aviso = await screen.findByText('No se pudo encontrar esta promoción', {}, { timeout: 10000 })
    expect(aviso).toBeInTheDocument()
    expect(screen.queryByText(/no existe o ya no está disponible/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Volver a la lista de promociones' })).toHaveAttribute('href', '/promociones')
  }, 30000)

  it('al editar se vuelve a leer la promoción de la API (no se usan datos viejos de la navegación)', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/promociones', { api })
    await screen.findByRole('row', { name: /Camisetas 10 %/ })
    api.datos.promociones.find((p) => p.id === 4).descuento_pct = '12.00' // cambió después de cargar la lista
    await usuario.click(screen.getByRole('link', { name: 'Editar Camisetas 10 %' }))
    expect(await screen.findByLabelText(/Descuento/)).toHaveValue('12.00')
  })

  it('activar o desactivar no reemplaza la tabla ni pierde el botón', async () => {
    const { usuario } = renderizarApp('/promociones')
    const boton = await screen.findByRole('button', { name: 'Desactivar Camisetas 10 %' })
    await usuario.click(boton)
    await screen.findByText('Promoción «Camisetas 10 %» desactivada.')
    expect(screen.queryByText(/Cargando promociones/)).not.toBeInTheDocument()
    expect(boton.isConnected).toBe(true)
    expect(boton).toHaveAccessibleName('Activar Camisetas 10 %')
    expect(boton).toHaveFocus()
  })
})
