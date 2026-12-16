import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const RUTA = '/asistente/consultas'
const consultas = (api) => api.solicitudes.filter((s) => s.ruta === RUTA)
const campo = () => screen.getByLabelText(/Tu pregunta/)
const datos = () => screen.getByRole('heading', { name: 'Datos reales de la base', level: 3 }).closest('article')

async function preguntar(usuario, texto) {
  await usuario.type(campo(), texto)
  await usuario.click(screen.getByRole('button', { name: 'Preguntar' }))
}
async function abrir(api = crearApiFalsa()) {
  const app = renderizarApp('/asistente', { api })
  await screen.findByRole('heading', { name: 'Asistente de IA', level: 1 })
  return { ...app, api }
}
const respuesta = (herramientas, texto = 'Respuesta de prueba.') => ({ estado: 200, cuerpo: { respuesta: texto, herramientas_usadas: herramientas } })

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('Asistente: formulario', () => {
  it('tiene etiqueta visible, contador de 1000 y explica que cada pregunta es independiente', async () => {
    const { usuario } = await abrir()
    expect(campo().tagName).toBe('TEXTAREA')
    expect(screen.getByText(/0 de 1000 caracteres/)).toBeInTheDocument()
    await usuario.type(campo(), 'hola')
    expect(screen.getByText(/4 de 1000 caracteres/)).toBeInTheDocument()
    expect(campo()).toHaveAccessibleDescription(/Enter envía; Shift\+Enter hace un salto de línea/)
    expect(screen.getByText(/no recuerda las anteriores/)).toBeInTheDocument()
  })

  it('cuenta caracteres y no unidades UTF-16: un emoji es uno, como en el backend', async () => {
    await abrir()
    fireEvent.change(campo(), { target: { value: '👕'.repeat(600) } })
    expect(screen.getByText(/600 de 1000 caracteres/)).toBeInTheDocument()
  })

  it('Enter envía y Shift+Enter hace un salto de línea', async () => {
    const { usuario, api } = await abrir()
    await usuario.type(campo(), 'línea uno{Shift>}{Enter}{/Shift}línea dos')
    expect(campo()).toHaveValue('línea uno\nlínea dos')
    expect(consultas(api)).toHaveLength(0)
    await usuario.type(campo(), '{Enter}')
    await screen.findByRole('heading', { name: 'Respuesta del asistente' })
    expect(consultas(api)).toHaveLength(1)
    expect(consultas(api)[0].cuerpo).toEqual({ pregunta: 'línea uno\nlínea dos' })
    expect(campo()).toHaveValue('')
  })

  it('ofrece 4 preguntas sugeridas que llenan el cuadro sin enviar', async () => {
    const { usuario, api } = await abrir()
    const grupo = screen.getByRole('group', { name: 'Preguntas de ejemplo' })
    const botones = within(grupo).getAllByRole('button')
    expect(botones).toHaveLength(4)
    await usuario.click(within(grupo).getByRole('button', { name: '¿Cuánto vale el inventario actual?' }))
    expect(campo()).toHaveValue('¿Cuánto vale el inventario actual?')
    expect(campo()).toHaveFocus()
    expect(consultas(api)).toHaveLength(0)
  })

  it('una pregunta vacía o de más de 1000 caracteres no se envía y dice por qué', async () => {
    const { usuario, api } = await abrir()
    await usuario.click(screen.getByRole('button', { name: 'Preguntar' }))
    expect(await screen.findByText('Error: Escribe una pregunta.')).toBeInTheDocument()
    expect(campo()).toHaveAttribute('aria-invalid', 'true')
    fireEvent.change(campo(), { target: { value: 'a'.repeat(1001) } })
    expect(screen.getByText(/1001 de 1000 caracteres/)).toHaveClass('excede')
    await usuario.click(screen.getByRole('button', { name: 'Preguntar' }))
    expect(await screen.findByText(/La pregunta tiene 1001 caracteres; el máximo es 1000/)).toBeInTheDocument()
    expect(consultas(api)).toHaveLength(0)
    fireEvent.change(campo(), { target: { value: `  ${'a'.repeat(1000)}  ` } })
    await usuario.click(screen.getByRole('button', { name: 'Preguntar' }))
    await screen.findByRole('heading', { name: 'Respuesta del asistente' })
  })
})

describe('Asistente: datos reales de cada herramienta', () => {
  it('stock_bajo: tabla con las variantes de la API y la nota de que la IA eligió la consulta', async () => {
    const { usuario } = await abrir()
    await preguntar(usuario, '¿Qué productos hay que reponer porque tienen stock bajo?')
    const articulo = (await screen.findByRole('heading', { name: 'Datos reales de la base', level: 3 })).closest('article')
    expect(within(articulo).getByRole('heading', { name: 'Variantes con stock bajo', level: 4 })).toBeInTheDocument()
    const tabla = within(articulo).getByRole('region', { name: 'Variantes con stock bajo' })
    expect(within(tabla).getByRole('row', { name: /JEAN-32-NEG/ })).toHaveTextContent('Stock bajo')
    expect(within(tabla).getByRole('row', { name: /JEAN-34-NEG/ })).toHaveTextContent('Agotado')
    expect(within(articulo).getByText(/el sistema escribió las cifras con los datos de la base/)).toBeInTheDocument()
    expect(within(articulo).getByText(/Revisa que la consulta sea la que querías/)).toBeInTheDocument()
    expect(articulo.textContent).not.toMatch(/variante_id|"items"|\{"/)
  })

  it('consultar_stock: variantes con stock y mínimo, y el argumento usado', async () => {
    const { usuario } = await abrir()
    await preguntar(usuario, '¿Cuántas unidades de jean hay?')
    const articulo = (await screen.findByRole('heading', { name: 'Datos reales de la base', level: 3 })).closest('article')
    expect(within(articulo).getByRole('heading', { name: 'Consulta de stock', level: 4 })).toBeInTheDocument()
    expect(within(articulo).getByText('Se consultó con:').parentElement).toHaveTextContent('Producto: jean')
    const fila = within(articulo).getByRole('row', { name: /JEAN-30-NEG/ })
    expect(fila).toHaveTextContent('Jeans')
    expect(fila).toHaveTextContent('Stock suficiente')
    expect(within(articulo).getAllByRole('row')).toHaveLength(5) // encabezado y 4 variantes de jean
  })

  it('ventas_por_periodo: totales de la API, días con movimiento y cuántos se omitieron', async () => {
    const api = crearApiFalsa()
    const real = api.responder({ metodo: 'GET', ruta: '/reportes/ventas-por-dia', consulta: { desde: '2026-12-01', hasta: '2026-12-31' }, token: 'token-admin' }).cuerpo
    const { usuario } = await abrir(api)
    await preguntar(usuario, '¿Cuánto vendimos este mes, restando las devoluciones?')
    const articulo = (await screen.findByRole('heading', { name: 'Datos reales de la base', level: 3 })).closest('article')
    const totales = within(within(articulo).getByLabelText('Totales del período'))
    expect(totales.getByText(`B/. ${real.totales.ventas_total}`)).toBeInTheDocument()
    expect(totales.getByText(`B/. ${real.totales.neto}`)).toBeInTheDocument()
    expect(within(articulo).getByText('Se consultó con:').parentElement).toHaveTextContent('Período: 01/12/2026 al 31/12/2026')
    const conMovimiento = real.dias.filter((d) => d.num_ventas > 0 || d.devoluciones_total !== '0.00')
    expect(within(articulo).getAllByRole('row')).toHaveLength(conMovimiento.length + 1)
    expect(within(articulo).getByText(new RegExp(`Se omitieron ${real.dias.length - conMovimiento.length} días sin ventas ni devoluciones`))).toBeInTheDocument()
    expect(within(articulo).getByText('B/. -21.40')).toBeInTheDocument()
  })

  it('mas_vendidos: categoría, período y agrupación como argumentos, y la tabla', async () => {
    const { usuario } = await abrir()
    await preguntar(usuario, '¿Qué tallas de jeans se vendieron más este mes?')
    const articulo = (await screen.findByRole('heading', { name: 'Datos reales de la base', level: 3 })).closest('article')
    const argumentos = within(articulo).getByText('Se consultó con:').parentElement
    expect(argumentos).toHaveTextContent('Categoría: Jeans')
    expect(argumentos).toHaveTextContent('Agrupado por: talla')
    expect(argumentos).toHaveTextContent('Período: 01/12/2026 al 31/12/2026')
    const filas = within(articulo).getAllByRole('row')
    expect(filas[1]).toHaveTextContent('32')
    expect(filas[1]).toHaveTextContent('6')
    expect(screen.getByText(/la talla 32 fue la más vendida/)).toBeInTheDocument()
  })

  it('valor_inventario: las cifras de la API en una lista, no en JSON', async () => {
    const api = crearApiFalsa()
    const real = api.responder({ metodo: 'GET', ruta: '/reportes/valor-inventario', consulta: {}, token: 'token-admin' }).cuerpo
    const { usuario } = await abrir(api)
    await preguntar(usuario, '¿Cuánto vale el inventario actual?')
    const articulo = (await screen.findByRole('heading', { name: 'Datos reales de la base', level: 3 })).closest('article')
    const cifras = within(within(articulo).getByLabelText('Cifras del inventario'))
    expect(cifras.getByText(`B/. ${real.valor_costo}`)).toBeInTheDocument()
    expect(cifras.getByText(`B/. ${real.valor_venta}`)).toBeInTheDocument()
    expect(within(articulo).getByText('Se consultó con:').parentElement).toHaveTextContent('sin filtros')
  })

  it('sin herramientas usadas lo dice y no inventa datos', async () => {
    const { usuario } = await abrir()
    await preguntar(usuario, 'Cuéntame un chiste')
    await screen.findByText(/No encontré datos de la tienda/)
    expect(datos()).toHaveTextContent('no consultó ningún dato de la tienda')
    expect(within(datos()).queryByRole('table')).not.toBeInTheDocument()
  })

  it('un resultado recortado lo dice con cuántas filas se muestran', async () => {
    const api = crearApiFalsa()
    const item = (n) => ({ variante_id: n, sku: `SKU-${n}`, producto_id: 1, producto: 'Camisa', categoria: 'Camisetas', talla: 'M', color: 'rojo', stock: 1, stock_minimo: 2, stock_bajo: true, producto_activo: true })
    api.forzar('POST', /^\/asistente\/consultas$/, respuesta([{ nombre: 'stock_bajo', argumentos: {}, resultado: { total: 100, mostrados: 2, truncado: true, recortado_por_tamano: true, items: [item(1), item(2)] } }]))
    const { usuario } = await abrir(api)
    await preguntar(usuario, 'stock bajo')
    const aviso = await screen.findByText('Resultado recortado')
    expect(aviso.parentElement).toHaveTextContent('la lista está incompleta')
    expect(aviso.parentElement).toHaveTextContent('Se muestran 2 de 100 variantes')
    expect(screen.getByRole('row', { name: /SKU-2/ })).toBeInTheDocument()
  })

  it('un resultado con forma inesperada no rompe la pantalla', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', /^\/asistente\/consultas$/, respuesta([
      { nombre: 'mas_vendidos', argumentos: null, resultado: { items: 'no es una lista', agrupar_por: 7 } },
      { nombre: 'otra_herramienta', argumentos: { x: { y: 1 } }, resultado: [1, 2, 3] },
      { nombre: 'stock_bajo', resultado: null },
      { nombre: 'consultar_stock', argumentos: {}, resultado: { total: 'x', items: [null, 5, { sku: { a: 1 }, stock: [] }] } },
      { nombre: 'ventas_por_periodo', argumentos: {}, resultado: { dias: [{ fecha: 3 }], totales: 'raro' } },
      { nombre: 'valor_inventario', argumentos: {}, resultado: { valor_costo: { a: 1 } } },
      { nombre: 'stock_bajo', argumentos: {}, resultado: { error: 'El resultado es demasiado grande para mostrarlo.', recortado_por_tamano: true } },
      { argumentos: {}, resultado: 'texto suelto' },
    ], 'Texto del modelo'))
    const { usuario } = await abrir(api)
    await preguntar(usuario, 'algo raro')
    expect(await screen.findByText('Texto del modelo')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Asistente de IA', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('El resultado es demasiado grande para mostrarlo.')).toBeInTheDocument()
    expect(screen.getByText('texto suelto')).toBeInTheDocument()
    expect(screen.getAllByText(/no reconoce la forma/).length).toBeGreaterThan(0)
  })
})

describe('Asistente: texto no confiable', () => {
  it('pinta el HTML malicioso como texto, sin enlaces automáticos y conservando los saltos de línea', async () => {
    const api = crearApiFalsa()
    const malo = '<img src=x onerror="window.__hackeado=1"> <b>negrita</b> <script>window.__hackeado=2</script>\nvisita https://malo.example/robar\nfin'
    api.forzar('POST', /^\/asistente\/consultas$/, respuesta([
      { nombre: 'consultar_stock', argumentos: { producto: '<i>x</i>' }, resultado: { total: 1, mostrados: 1, truncado: false, items: [{ variante_id: 1, sku: '<script>alert(1)</script>', producto: '<img src=y onerror=alert(2)>', categoria: 'c', talla: 'M', color: 'rojo', stock: 1, stock_minimo: 1, stock_bajo: true, producto_activo: true }] } },
    ], malo))
    const { usuario } = await abrir(api)
    await preguntar(usuario, '<b>hola</b> https://otro.example')
    const respuestaEl = await screen.findByText(/visita https:\/\/malo\.example\/robar/)
    expect(respuestaEl.textContent).toBe(malo)
    expect(respuestaEl).toHaveClass('texto-plano')
    const raiz = document.querySelector('main')
    expect(raiz.querySelector('img, script, b, i')).toBeNull()
    expect(raiz.querySelector('a[href*="example"]')).toBeNull()
    expect(window.__hackeado).toBeUndefined()
    expect(screen.getByText('<script>alert(1)</script>')).toBeInTheDocument()
    expect(screen.getByText('<img src=y onerror=alert(2)>')).toBeInTheDocument()
    expect(screen.getByText('<b>hola</b> https://otro.example')).toBeInTheDocument()
  })
})

describe('Asistente: espera', () => {
  function esperando() {
    let resolver
    const pendiente = new Promise((r) => {
      resolver = r
    })
    return { pendiente, resolver }
  }

  it('mientras espera cuenta segundos, avisa que tarda cerca de 2 minutos, bloquea el envío y no anuncia cada segundo', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    const { pendiente, resolver } = esperando()
    const api = crearApiFalsa()
    const app = renderizarApp('/asistente', { api })
    await screen.findByRole('heading', { name: 'Asistente de IA', level: 1 })
    const original = fetch
    let senal
    let envios = 0
    vi.stubGlobal('fetch', (url, opciones) => {
      if (String(url).includes(RUTA)) {
        envios += 1
        senal = opciones.signal
        return pendiente
      }
      return original(url, opciones)
    })
    fireEvent.change(campo(), { target: { value: '¿Cuánto vale el inventario actual?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Preguntar' }))

    expect(await screen.findByText('Consultando al asistente…')).toBeInTheDocument()
    expect(screen.getByText(/Puede tardar cerca de 2 minutos/, { selector: '.espera p' })).toBeInTheDocument()
    const boton = screen.getByRole('button', { name: 'Consultando…' })
    expect(boton).toBeDisabled()
    const vivo = screen.getByRole('status')
    const textoVivo = vivo.textContent
    expect(textoVivo).toContain('Puede tardar cerca de 2 minutos')
    expect(campo()).toHaveAttribute('readonly')

    act(() => vi.advanceTimersByTime(3000))
    expect(screen.getByText('Van 3 s.')).toHaveAttribute('aria-hidden', 'true')
    act(() => vi.advanceTimersByTime(62000))
    expect(screen.getByText('Van 65 s.')).toBeInTheDocument()
    expect(vivo.textContent).toBe(textoVivo) // la región en vivo no cambia con los segundos

    // Enter y clic mientras espera no mandan otra pregunta.
    fireEvent.keyDown(campo(), { key: 'Enter' })
    fireEvent.click(boton)
    expect(envios).toBe(1)
    // El cliente no pone un límite propio: pasados los 180 s del servidor sigue esperando la respuesta.
    act(() => vi.advanceTimersByTime(120000))
    expect(senal.aborted).toBe(false)

    resolver({ ok: true, status: 200, json: async () => ({ respuesta: 'Listo.', herramientas_usadas: [] }) })
    expect(await screen.findByText('Listo.')).toBeInTheDocument()
    expect(screen.queryByText('Consultando al asistente…')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Preguntar' })).toBeEnabled()
    await act(async () => {}) // deja terminar los efectos pendientes de React
    expect(vi.getTimerCount()).toBe(0)
    app.usuario // sin uso
  })

  it('al salir de la pantalla limpia el temporizador y cancela la espera', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    const { pendiente } = esperando()
    renderizarApp('/asistente')
    await screen.findByRole('heading', { name: 'Asistente de IA', level: 1 })
    const original = fetch
    let senal
    vi.stubGlobal('fetch', (url, opciones) => {
      if (String(url).includes(RUTA)) {
        senal = opciones.signal
        return pendiente
      }
      return original(url, opciones)
    })
    fireEvent.change(campo(), { target: { value: 'hola' } })
    fireEvent.click(screen.getByRole('button', { name: 'Preguntar' }))
    await screen.findByText('Consultando al asistente…')
    await act(async () => {}) // deja terminar los efectos pendientes de React
    expect(vi.getTimerCount()).toBe(1)
    fireEvent.click(screen.getByRole('link', { name: 'Productos' }))
    await screen.findByRole('heading', { name: 'Productos', level: 1 })
    expect(vi.getTimerCount()).toBe(0)
    expect(senal.aborted).toBe(true)
  })
})

describe('Asistente: errores', () => {
  it('503 no disponible: lo explica, conserva la pregunta y permite reintentar', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', /^\/asistente\/consultas$/, api.error(503, 'ASISTENTE_NO_DISPONIBLE', 'El asistente no está disponible en este momento.'), 1)
    const { usuario } = await abrir(api)
    await preguntar(usuario, '¿Cuánto vale el inventario actual?')
    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('El asistente no está disponible')
    expect(alerta).toHaveTextContent('atendiendo otra pregunta')
    expect(campo()).toHaveValue('¿Cuánto vale el inventario actual?')
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText(/El inventario vale/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(consultas(api)).toHaveLength(2)
    expect(campo()).toHaveValue('')
  })

  it('504 tiempo agotado: mensaje propio y la pregunta no se pierde', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', /^\/asistente\/consultas$/, api.error(504, 'ASISTENTE_TIEMPO_AGOTADO', 'El asistente no respondió a tiempo.'))
    const { usuario } = await abrir(api)
    await preguntar(usuario, 'stock bajo')
    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('El asistente tardó demasiado')
    expect(alerta).toHaveTextContent('El asistente no respondió a tiempo.')
    expect(campo()).toHaveValue('stock bajo')
    expect(screen.getByRole('button', { name: 'Preguntar' })).toBeEnabled()
  })

  it('422 de la pregunta se muestra en su campo', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', /^\/asistente\/consultas$/, api.error(422, 'VALIDACION_FALLIDA', 'Datos no válidos.', [{ campo: 'pregunta', problema: 'Texto demasiado largo.' }]))
    const { usuario } = await abrir(api)
    await preguntar(usuario, 'hola')
    expect(await screen.findByText('Error: Texto demasiado largo.')).toBeInTheDocument()
    expect(campo()).toHaveAttribute('aria-invalid', 'true')
    expect(campo()).toHaveValue('hola')
  })

  it('sin conexión también conserva la pregunta', async () => {
    const api = crearApiFalsa()
    api.perderRespuesta('POST', /^\/asistente\/consultas$/)
    const { usuario } = await abrir(api)
    await preguntar(usuario, 'hola')
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo conectar con el servidor')
    expect(campo()).toHaveValue('hola')
  })

  it('el historial vive en la pantalla: la más reciente primero, y se pierde al salir', async () => {
    const { usuario } = await abrir()
    await preguntar(usuario, '¿Qué productos hay que reponer porque tienen stock bajo?')
    await screen.findByRole('heading', { name: 'Respuesta del asistente' })
    await preguntar(usuario, '¿Cuánto vale el inventario actual?')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(2))
    expect(within(screen.getAllByRole('article')[0]).getByText('¿Cuánto vale el inventario actual?')).toBeInTheDocument()
    await usuario.click(screen.getByRole('link', { name: 'Productos' }))
    await screen.findByRole('heading', { name: 'Productos', level: 1 })
    await usuario.click(screen.getByRole('link', { name: 'Asistente de IA' }))
    await screen.findByRole('heading', { name: 'Asistente de IA', level: 1 })
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
})
