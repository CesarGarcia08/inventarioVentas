import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'
import { agruparVariantes } from '../utilidades/catalogo.js'
import { hoyPanama, nombreDelMes } from '../utilidades/fechas.js'
import { AZUL_MEZCLILLA, colorDe, tipoDePrenda } from '../utilidades/prendas.js'

const MES = nombreDelMes(hoyPanama())
const pedir = (api, ruta, consulta = {}) => api.responder({ metodo: 'GET', ruta, consulta, token: 'token-admin' }).cuerpo
const rutas = (api) => api.solicitudes.map((s) => s.ruta)
const caja = (nombre) => screen.getByRole('heading', { name: nombre }).closest('section, .etq')

beforeEach(() => localStorage.clear())
afterEach(() => vi.restoreAllMocks())

describe('Inicio del administrador', () => {
  it('saluda por el primer nombre y ofrece las tareas de cada día', async () => {
    renderizarApp('/')
    expect(await screen.findByRole('heading', { name: 'Hola, Ana', level: 1 })).toBeInTheDocument()
    const tareas = within(screen.getByRole('navigation', { name: 'Tareas de hoy' })).getAllByRole('link')
    expect(tareas.map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
      ['Nueva venta', '/ventas/nueva'],
      ['Registrar compra', '/compras/nueva'],
      ['Ajustar inventario', '/inventario/ajustes'],
      ['Ver reportes', '/reportes'],
    ])
    await waitFor(() => expect(document.title).toContain('Inicio'))
  })

  it('muestra las cifras tal como llegan de la API, sin calcular nada', async () => {
    const api = crearApiFalsa()
    const hoy = hoyPanama()
    // Totales que no salen de sumar los días: si la pantalla sumara, se vería otra cosa.
    api.forzar('GET', /^\/reportes\/ventas-por-dia$/, { estado: 200, cuerpo: { dias: [{ fecha: hoy, num_ventas: 1, ventas_total: '5.00', devoluciones_total: '0.00', neto: '5.00' }], totales: { num_ventas: 1, ventas_total: '1234.56', devoluciones_total: '7.89', neto: '1226.67' } } })
    const ganancia = pedir(api, '/reportes/ganancia', { desde: hoy, hasta: hoy })
    api.forzar('GET', /^\/reportes\/ganancia$/, { estado: 200, cuerpo: { ...ganancia, totales: { ...ganancia.totales, ganancia: '-12.34' } } })
    renderizarApp('/', { api })
    const ventas = within((await screen.findByRole('heading', { name: 'Ventas de hoy' })).closest('.etq'))
    expect(await ventas.findByText('1234.56', { exact: false, selector: '.cifra' })).toBeInTheDocument()
    expect(ventas.getByText('1 venta registrada')).toBeInTheDocument()
    expect(ventas.getByText('B/. 7.89')).toBeInTheDocument()
    const deMes = within(caja(`Ganancia de ${MES}`))
    expect(await deMes.findByText('-12.34', { exact: false, selector: '.cifra' })).toHaveClass('negativa')
    expect(deMes.getByText('Pérdida en lo que va del mes')).toBeInTheDocument()
  })

  it('pide hoy para las ventas y del día 1 a hoy para la ganancia y los más vendidos', async () => {
    const api = crearApiFalsa()
    renderizarApp('/', { api })
    await screen.findByRole('heading', { name: 'Hola, Ana' })
    const hoy = hoyPanama()
    const de = (ruta) => api.solicitudes.find((s) => s.ruta === ruta)?.consulta
    await waitFor(() => expect(de('/reportes/mas-vendidos')).toBeTruthy())
    expect(de('/reportes/ventas-por-dia')).toMatchObject({ desde: hoy, hasta: hoy })
    expect(de('/reportes/ganancia')).toMatchObject({ desde: `${hoy.slice(0, 8)}01`, hasta: hoy })
    expect(de('/reportes/mas-vendidos')).toMatchObject({ desde: `${hoy.slice(0, 8)}01`, hasta: hoy, agrupar_por: 'producto' })
  })

  it('las alertas dicen el stock de ahora, no el de cuando se emitieron', async () => {
    const api = crearApiFalsa()
    const abiertas = pedir(api, '/alertas-stock', { estado: 'abiertas' })
    const variantes = pedir(api, '/variantes', { tamano: '100' })
    const [una, otra] = abiertas.items
    const cuerpo = { ...variantes, items: variantes.items.map((v) => (v.id === una.variante_id ? { ...v, stock: 0 } : v.id === otra.variante_id ? { ...v, stock: 1 } : v)) }
    api.forzar('GET', /^\/variantes$/, { estado: 200, cuerpo })
    renderizarApp('/', { api })
    expect(await screen.findByRole('heading', { name: `${abiertas.total} alertas de stock abiertas` })).toBeInTheDocument()
    const lista = within(screen.getByRole('list', { name: /alertas de stock abiertas/ }))
    expect(await lista.findByText('Agotada')).toBeInTheDocument()
    expect(lista.getByText('Queda 1')).toBeInTheDocument()
    const producto = variantes.items.find((v) => v.id === una.variante_id).producto.id
    expect(lista.getAllByRole('link')[0]).toHaveAttribute('href', `/productos/${producto}`)
  })

  it('si no se sabe el stock de ahora, dice "Stock bajo" y no inventa un número', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/variantes$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
    renderizarApp('/', { api })
    const lista = within(await screen.findByRole('list', { name: /alertas de stock abiertas/ }))
    expect((await lista.findAllByText('Stock bajo')).length).toBe(lista.getAllByRole('listitem').length)
    expect(lista.queryByText(/Quedan|Agotada/)).not.toBeInTheDocument()
    expect(lista.getAllByRole('link')[0]).toHaveAttribute('href', '/alertas')
  })

  it('con más de seis alertas avisa que son las más recientes', async () => {
    const api = crearApiFalsa()
    const abiertas = pedir(api, '/alertas-stock', { estado: 'abiertas' })
    api.forzar('GET', /^\/alertas-stock$/, { estado: 200, cuerpo: { ...abiertas, total: 15, items: Array.from({ length: 6 }, (_, i) => ({ ...abiertas.items[0], id: 100 + i })) } })
    renderizarApp('/', { api })
    expect(await screen.findByRole('heading', { name: /15 alertas de stock abiertas\s*Las 6 más recientes/ })).toBeInTheDocument()
  })

  it('una tienda recién instalada se entiende: sin alertas, sin ventas y sin más vendidos', async () => {
    const api = crearApiFalsa()
    const vacio = { estado: 200, cuerpo: { items: [], total: 0, pagina: 1, tamano: 6 } }
    for (const ruta of [/^\/alertas-stock$/, /^\/ventas$/, /^\/reportes\/mas-vendidos$/]) api.forzar('GET', ruta, vacio)
    renderizarApp('/', { api })
    expect(await screen.findByRole('heading', { name: 'No hay alertas de stock abiertas' })).toBeInTheDocument()
    expect(screen.getByText(/Cuando una variante llegue a su stock mínimo/)).toBeInTheDocument()
    expect(await screen.findByText('Todavía no hay ventas. La primera aparecerá aquí.')).toBeInTheDocument()
    expect(screen.getByText('Todavía no hay ventas este mes.')).toBeInTheDocument()
  })

  it('si un bloque falla, los demás siguen y se puede reintentar solo ese', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/reportes\/ganancia$/, api.error(500, 'ERROR_INTERNO', 'No se pudo calcular.'), 1)
    const { usuario } = renderizarApp('/', { api })
    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No se pudo cargar: la ganancia del mes. No se pudo calcular.')
    expect(await screen.findByText(/ventas? registradas?/)).toBeInTheDocument()
    expect(await screen.findByText(/Inventario de hoy/)).toBeInTheDocument()
    const antes = rutas(api).filter((r) => r === '/reportes/ventas-por-dia').length
    await usuario.click(within(aviso).getByRole('button', { name: 'Reintentar: la ganancia del mes' }))
    expect(await within(caja(`Ganancia de ${MES}`)).findByText(/sin ITBMS/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(rutas(api).filter((r) => r === '/reportes/ventas-por-dia')).toHaveLength(antes)
  })
})

describe('Inicio del vendedor', () => {
  const abrir = async (api = crearApiFalsa()) => {
    const app = renderizarApp('/', { rol: 'vendedor', api })
    await screen.findByRole('heading', { name: 'Hola, Luis', level: 1 })
    return { ...app, api }
  }

  it('ofrece vender y registrar una devolución, y no pide ni muestra nada de administración', async () => {
    const { api } = await abrir()
    const tareas = within(screen.getByRole('navigation', { name: 'Tareas de hoy' })).getAllByRole('link')
    expect(tareas.map((a) => [a.textContent, a.getAttribute('href')])).toEqual([['Nueva venta', '/ventas/nueva'], ['Registrar devolución', '/ventas']])
    await screen.findByRole('link', { name: 'Jeans' })
    expect(rutas(api).filter((r) => /reportes|alertas|compras|proveedores|inventario|asistente/.test(r))).toEqual([])
    expect(api.solicitudes.filter((s) => s.consulta?.stock_bajo)).toEqual([])
    expect(screen.queryByText(/ganancia|costo|inventario de hoy/i)).not.toBeInTheDocument()
  })

  it('cuelga las promociones vigentes con su porcentaje, a qué se aplican y hasta cuándo', async () => {
    const api = crearApiFalsa()
    const base = { fecha_inicio: '2026-12-01', activa: true, vigente: true }
    api.forzar('GET', /^\/promociones\/vigentes$/, { estado: 200, cuerpo: [
      { ...base, id: 1, nombre: 'Semana del jean', descuento_pct: '12.50', fecha_fin: '2026-12-31', categoria: { id: 2, nombre: 'Jeans' } },
      { ...base, id: 2, nombre: 'Fin de año', descuento_pct: '10.00', fecha_fin: '2026-12-24', categoria: null },
    ] })
    await abrir(api)
    const lista = await screen.findByRole('list', { name: /Promociones vigentes/ })
    const [jean, todo] = within(lista).getAllByRole('listitem')
    expect(jean).toHaveTextContent('12.5%Semana del jeanJeansHasta el 31/12/2026')
    expect(todo).toHaveTextContent('10%Fin de añoToda la tiendaHasta el 24/12/2026')
  })

  it('sin promociones lo explica', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/promociones\/vigentes$/, { estado: 200, cuerpo: [] })
    await abrir(api)
    expect(await screen.findByText(/Hoy no hay promociones/)).toBeInTheDocument()
  })

  it('busca una prenda con Enter y muestra precio y disponibles; al borrar vuelven las categorías', async () => {
    const { usuario, api } = await abrir()
    const campo = screen.getByLabelText('SKU o nombre')
    await usuario.type(campo, 'jean{Enter}')
    const lista = await screen.findByRole('list', { name: 'Prendas encontradas' })
    expect(within(lista).getAllByText('B/. 45.50').length).toBeGreaterThan(0)
    expect(within(lista).getAllByText(/disponible|Agotada/).length).toBe(within(lista).getAllByRole('listitem').length)
    expect(api.solicitudes.filter((s) => s.ruta === '/variantes').map((s) => s.consulta.q)).toEqual(['jean']) // una sola consulta, al enviar
    await usuario.clear(campo)
    expect(await screen.findByRole('link', { name: 'Jeans' })).toHaveAttribute('href', expect.stringMatching(/^\/productos\?categoria_id=\d+$/))
  })

  it('una búsqueda sin resultados lo dice con la palabra buscada', async () => {
    const { usuario } = await abrir()
    await usuario.type(screen.getByLabelText('SKU o nombre'), 'zzz{Enter}')
    expect(await screen.findByText(/No hay prendas con «zzz»/)).toBeInTheDocument()
  })

  it('desde una venta reciente se puede devolver', async () => {
    await abrir()
    const enlaces = await screen.findAllByRole('link', { name: /^Devolver de la venta #/ })
    const numero = enlaces[0].getAttribute('aria-label').match(/#(\d+)/)[1]
    expect(enlaces[0]).toHaveAttribute('href', `/ventas/${numero}/devolver`)
  })
})

describe('menú reducible', () => {
  it('el logo lo reduce y lo expande, y los enlaces conservan su nombre', async () => {
    const { usuario } = renderizarApp('/productos')
    const menu = await screen.findByRole('navigation', { name: 'Menú principal' })
    const logo = screen.getByRole('button', { name: 'Percha, reducir menú' })
    expect(logo).toHaveAttribute('aria-expanded', 'true')
    const nombres = () => within(menu).getAllByRole('link').map((a) => a.textContent)
    const antes = nombres()
    await usuario.click(logo)
    expect(screen.getByRole('button', { name: 'Percha, expandir menú' })).toHaveAttribute('aria-expanded', 'false')
    expect(document.querySelector('.app')).toHaveClass('menu-reducido')
    expect(nombres()).toEqual(antes)
    expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
    await usuario.click(screen.getByRole('button', { name: 'Percha, expandir menú' }))
    expect(document.querySelector('.app')).not.toHaveClass('menu-reducido')
  })

  it('recuerda la elección al volver a abrir', async () => {
    localStorage.setItem('percha.menu', 'reducido')
    const { usuario } = renderizarApp('/productos')
    await usuario.click(await screen.findByRole('button', { name: 'Percha, expandir menú' }))
    expect(localStorage.getItem('percha.menu')).toBe('expandido')
  })

  it('reducido, el nombre de la opción sale al señalarla o al llegar con el teclado, y Escape lo quita', async () => {
    localStorage.setItem('percha.menu', 'reducido')
    const { usuario } = renderizarApp('/productos')
    await usuario.hover(await screen.findByRole('link', { name: 'Reportes' }))
    expect(document.querySelector('.globo')).toHaveTextContent('Reportes')
    await usuario.unhover(screen.getByRole('link', { name: 'Reportes' }))
    expect(document.querySelector('.globo')).toBeNull()
    screen.getByRole('link', { name: 'Ventas' }).focus()
    await waitFor(() => expect(document.querySelector('.globo')).toHaveTextContent('Ventas'))
    await usuario.keyboard('{Escape}')
    expect(document.querySelector('.globo')).toBeNull()
  })

  it('sin localStorage el menú funciona igual', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(function (clave) {
      if (this === localStorage) throw new Error('bloqueado')
      return clave === 'percha.token' ? 'token-admin' : null
    })
    const guardar = Storage.prototype.setItem
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function (...a) {
      if (this === localStorage) throw new Error('bloqueado')
      return guardar.apply(this, a)
    })
    const { usuario } = renderizarApp('/productos')
    await usuario.click(await screen.findByRole('button', { name: 'Percha, reducir menú' }))
    expect(document.querySelector('.app')).toHaveClass('menu-reducido')
  })
})

describe('colores reales de los productos', () => {
  const variante = (id, producto, color) => ({ id, color, stock: 1, producto: { id: producto, nombre: `P${producto}` }, categoria: { nombre: 'Jeans' } })

  it('agrupa los colores por producto, sin repetirlos aunque cambien las mayúsculas', () => {
    const { productos, variantes } = agruparVariantes([variante(1, 7, 'negro'), variante(2, 7, 'Negro'), variante(3, 7, 'azul'), variante(4, 8, 'rojo')])
    expect(productos.get(7)).toEqual({ categoria: 'Jeans', colores: ['negro', 'azul'] })
    expect(productos.get(8).colores).toEqual(['rojo'])
    expect(variantes.get(3).color).toBe('azul')
  })

  it('el dibujo se tiñe con el color señalado y vuelve al primero', async () => {
    const { usuario } = renderizarApp('/productos')
    const fila = await screen.findByRole('row', { name: /Jean slim/ })
    const tono = () => fila.querySelector('.ficha svg > path:not([fill="none"])').getAttribute('fill')
    const colores = await within(fila).findAllByRole('listitem')
    const [primero, segundo] = colores.map((c) => colorDe(c.textContent).hex)
    expect(tono()).toBe(primero)
    await usuario.hover(colores[1])
    expect(tono()).toBe(segundo)
    await usuario.unhover(colores[1])
    expect(tono()).toBe(primero)
  })

  it('si los colores no cargan, la lista sigue igual con el azul mezclilla', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/variantes$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
    renderizarApp('/productos', { api })
    const fila = await screen.findByRole('row', { name: /Jean slim/ })
    await waitFor(() => expect(rutas(api)).toContain('/variantes'))
    await waitFor(() => expect(within(fila).getByText('—')).toBeInTheDocument()) // mientras carga dice «Cargando…»
    expect(fila.querySelector('.ficha svg > path:not([fill="none"])')).toHaveAttribute('fill', AZUL_MEZCLILLA)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('los accesorios tienen su propio dibujo según el nombre', () => {
    const casos = { 'Gorra deportiva': 'gorra', 'Sombrero de paja': 'sombrero', 'Cinturón de cuero': 'cinturon', 'Cartera de mano': 'cartera' }
    for (const [nombre, tipo] of Object.entries(casos)) expect(tipoDePrenda('Accesorios', nombre)).toBe(tipo)
    expect(tipoDePrenda('Jeans', 'Jean con cinturón')).toBe('pantalon') // la categoría manda
  })
})
