import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'
import { AZUL_MEZCLILLA, colorDe, compararTallas, DIBUJOS, esOscuro, NEUTRO, tipoDePrenda } from '../utilidades/prendas.js'
import Perchero from './Perchero.jsx'
import Prenda from './Prenda.jsx'

describe('Perchero', () => {
  const original = HTMLCanvasElement.prototype.getContext
  afterEach(() => {
    HTMLCanvasElement.prototype.getContext = original
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('sin lienzo (como en jsdom) se monta, muestra el formulario y se desmonta sin errores', () => {
    const cargar = vi.fn()
    const { unmount } = render(<Perchero cargarImagenes={cargar}><main><button>Entrar</button></main></Perchero>)
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeInTheDocument()
    expect(screen.getByText('Cada prenda en su lugar.')).toBeInTheDocument()
    expect(cargar).not.toHaveBeenCalled() // no hay nada que dibujar
    expect(() => unmount()).not.toThrow()
  })

  it('si el contexto del lienzo lanza un error, el formulario sigue funcionando', () => {
    HTMLCanvasElement.prototype.getContext = () => {
      throw new Error('sin lienzo')
    }
    render(<Perchero><button>Entrar</button></Perchero>)
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeInTheDocument()
  })

  it('si las prendas no se pueden dibujar, no se rompe nada ni queda un error sin atender', async () => {
    HTMLCanvasElement.prototype.getContext = () => contextoFalso()
    const sinAtender = []
    const registrar = (motivo) => sinAtender.push(motivo)
    process.on('unhandledRejection', registrar)
    const cargar = vi.fn(() => Promise.reject(new Error('sin imágenes')))
    render(<Perchero cargarImagenes={cargar}><button>Entrar</button></Perchero>)
    await waitFor(() => expect(cargar).toHaveBeenCalledTimes(1))
    await cargar.mock.results[0].value.catch(() => {}) // la promesa ya se rechazó
    await new Promise((r) => setImmediate(r)) // deja correr los avisos de "rechazo sin atender" de Node
    process.off('unhandledRejection', registrar)
    expect(sinAtender).toEqual([]) // el componente atendió el rechazo
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeInTheDocument()
  })

  function contextoFalso() {
    return {
      setTransform() {}, clearRect() {}, fillRect() {}, save() {}, restore() {}, translate() {}, rotate() {},
      scale() {}, transform() {}, drawImage() {}, createLinearGradient: () => ({ addColorStop() {} }),
    }
  }
  const imagenesFalsas = () => Promise.resolve({ gancho: {}, img: new Proxy({}, { get: () => ({}) }) })

  function prepararNavegador({ reducir = false } = {}) {
    HTMLCanvasElement.prototype.getContext = () => contextoFalso()
    const pedidos = []
    const cancelados = []
    let siguiente = 1
    vi.stubGlobal('requestAnimationFrame', (f) => { pedidos.push(f); return siguiente++ })
    vi.stubGlobal('cancelAnimationFrame', (id) => cancelados.push(id))
    const oyentes = []
    const mq = { matches: reducir, addEventListener: (t, f) => oyentes.push(f), removeEventListener: () => {} }
    vi.stubGlobal('matchMedia', () => mq)
    return { pedidos, cancelados, mq, oyentes }
  }

  it('con lienzo anima, se pausa con la pestaña oculta y limpia todo al desmontar', async () => {
    const { pedidos, cancelados } = prepararNavegador()
    const quitarVentana = vi.spyOn(window, 'removeEventListener')
    const quitarDocumento = vi.spyOn(document, 'removeEventListener')
    const { unmount } = render(<Perchero cargarImagenes={imagenesFalsas}><button>Entrar</button></Perchero>)
    await waitFor(() => expect(pedidos.length).toBe(1)) // empezó a animar
    act(() => pedidos[0](16)) // un cuadro
    expect(pedidos.length).toBe(2)

    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true })
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    expect(cancelados.length).toBeGreaterThan(0) // pestaña oculta: se detiene
    const antes = pedidos.length
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    expect(pedidos.length).toBe(antes + 1) // vuelve a animar

    unmount()
    expect(quitarVentana).toHaveBeenCalledWith('resize', expect.any(Function))
    expect(quitarDocumento).toHaveBeenCalledWith('visibilitychange', expect.any(Function))
    const despues = pedidos.length
    act(() => pedidos.at(-1)(32)) // un cuadro pendiente tras desmontar no pide otro
    expect(pedidos.length).toBe(despues)
  })

  it('con movimiento reducido dibuja una vez y no pide cuadros de animación', async () => {
    const { pedidos } = prepararNavegador({ reducir: true })
    const impulsos = []
    const { unmount } = render(<Perchero cargarImagenes={() => imagenesFalsas().then((x) => { impulsos.push(1); return x })}><button>Entrar</button></Perchero>)
    await waitFor(() => expect(impulsos.length).toBe(1))
    await new Promise((r) => setTimeout(r, 20))
    expect(pedidos.length).toBe(0)
    unmount()
  })

  it('si el usuario activa "reducir movimiento" mientras tanto, la animación se detiene', async () => {
    const { pedidos, cancelados, mq, oyentes } = prepararNavegador()
    render(<Perchero cargarImagenes={imagenesFalsas}><button>Entrar</button></Perchero>)
    await waitFor(() => expect(pedidos.length).toBe(1))
    mq.matches = true
    act(() => oyentes.forEach((f) => f()))
    expect(cancelados.length).toBeGreaterThan(0)
  })
})

describe('inicio de sesión con el perchero', () => {
  it('el formulario funciona sin lienzo: errores del servidor, "enviando" y aviso de sesión vencida dentro de la etiqueta', async () => {
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null })
    const etiqueta = (await screen.findByRole('heading', { name: 'Iniciar sesión' })).closest('.etiqueta')
    await usuario.type(screen.getByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'mala')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await within(etiqueta).findByRole('alert')).toHaveTextContent('Correo o contraseña incorrectos.')
  })

  it('Ver / Ocultar cambia el tipo del campo y el nombre del botón', async () => {
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null })
    const clave = await screen.findByLabelText('Contraseña')
    const boton = screen.getByRole('button', { name: /Ver la contraseña/ })
    expect(clave).toHaveAttribute('type', 'password')
    await usuario.click(boton)
    expect(clave).toHaveAttribute('type', 'text')
    expect(screen.getByRole('button', { name: /Ocultar la contraseña/ })).toBeInTheDocument() // el nombre cambia, no hace falta aria-pressed
  })

  it('la sesión vencida se avisa dentro de la etiqueta', async () => {
    renderizarApp('/compras', { rol: 'administrador', api: (() => { const a = crearApiFalsa(); a.forzar('GET', /^\/compras$/, a.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'), 1); return a })() })
    const aviso = await screen.findByText(/Tu sesión venció/)
    expect(aviso.closest('.etiqueta')).not.toBeNull()
  })

  it('muestra "Entrando…" y bloquea el botón mientras espera', async () => {
    const { usuario, fetch } = renderizarApp('/iniciar-sesion', { rol: null })
    const original = fetch.getMockImplementation()
    fetch.mockImplementation((url, op) => (url === '/api/auth/login' ? new Promise(() => {}) : original(url, op)))
    await usuario.type(await screen.findByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('button', { name: 'Entrando…' })).toBeDisabled()
  })
})

describe('prendas del catálogo', () => {
  it('elige el dibujo por el nombre de la categoría', () => {
    const casos = { Camisetas: 'camiseta', Hoodies: 'hoodie', Sudaderas: 'hoodie', Chaquetas: 'chaqueta', Jeans: 'pantalon', Pantalones: 'pantalon', Vestidos: 'vestido', Blusas: 'blusa', Faldas: 'falda', Zapatos: 'zapatos', 'Zapatillas deportivas': 'zapatos' }
    for (const [categoria, tipo] of Object.entries(casos)) expect(tipoDePrenda(categoria)).toBe(tipo)
  })

  it('una categoría desconocida (o vacía) usa la prenda genérica', () => {
    for (const c of ['Accesorios', 'Cosas raras', '', null, undefined]) expect(tipoDePrenda(c)).toBe('generica')
    expect(DIBUJOS.generica.cuerpo).toBeTruthy()
  })

  it('los colores conocidos dan su tono y los desconocidos un tono neutro', () => {
    expect(colorDe('Negro')).toEqual({ hex: '#262a33', conocido: true })
    expect(colorDe('azul marino').conocido).toBe(true)
    expect(colorDe('Marrón').conocido).toBe(true)
    expect(colorDe('turbio galáctico')).toEqual({ hex: NEUTRO, conocido: false })
    expect(colorDe(undefined).conocido).toBe(false)
    expect(esOscuro('#262a33')).toBe(true)
    expect(esOscuro('#fbfaf6')).toBe(false)
  })

  it('las tallas se ordenan como en una tienda', () => {
    expect(['XL', 'M', 'S', 'L', 'XS'].sort(compararTallas)).toEqual(['XS', 'S', 'M', 'L', 'XL'])
    expect(['34', '30', '32'].sort(compararTallas)).toEqual(['30', '32', '34'])
    expect(['M', '32', 'Única'].sort(compararTallas)).toEqual(['32', 'M', 'Única'])
  })

  it('el dibujo es decorativo (aria-hidden), no tiene textos y se tiñe con el color', () => {
    const { container } = render(<Prenda categoria="Camisetas" color="rojo" />)
    const svg = container.querySelector('svg')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg.querySelector('text')).toBeNull()
    expect(svg.querySelector('path[fill="#c23b3b"]')).not.toBeNull()
  })

  it('con color desconocido o ausente usa el tono neutro y no se rompe', () => {
    for (const color of ['color raro', undefined]) {
      const { container, unmount } = render(<Prenda categoria="Cosas raras" color={color} colgada />)
      expect(container.querySelector(`path[fill="${NEUTRO}"]`)).not.toBeNull()
      unmount()
    }
  })
})

describe('lista y detalle con prendas y matriz', () => {
  it('la lista muestra un dibujo por producto y la categoría escrita', async () => {
    renderizarApp('/productos')
    await screen.findByRole('link', { name: 'Jean slim' })
    expect(document.querySelectorAll('.ficha svg[aria-hidden="true"]').length).toBe(8)
    expect(screen.getAllByText('Jeans').length).toBeGreaterThan(0)
  })

  it('las pestañas Todos, Activos e Inactivos solo las ve el administrador', async () => {
    renderizarApp('/productos?activo=false')
    await screen.findByRole('link', { name: 'Gorra de lana' })
    expect(screen.getByRole('link', { name: 'Inactivos' })).toHaveAttribute('aria-current', 'true')
    expect(screen.queryByRole('link', { name: 'Gorra de lana' }) && screen.queryByRole('link', { name: 'Jean slim' })).not.toBeInTheDocument()
    cleanup()
    renderizarApp('/productos', { rol: 'vendedor' })
    await screen.findByRole('link', { name: 'Jean slim' })
    expect(screen.queryByRole('navigation', { name: 'Estado de los productos' })).not.toBeInTheDocument()
  })

  it('la matriz muestra stock por talla y color, con texto para stock bajo y agotado', async () => {
    renderizarApp('/productos/7')
    await screen.findByRole('heading', { name: 'Tallas y colores' })
    const matriz = screen.getByRole('table', { name: /Stock por color y talla/ })
    const negro = within(matriz).getByRole('row', { name: /Negro/ })
    expect(within(negro).getByText('Suficiente')).toBeInTheDocument()
    expect(within(negro).getByText('Stock bajo')).toBeInTheDocument()
    expect(within(negro).getByText('Agotado')).toBeInTheDocument()
    const azul = within(matriz).getByRole('row', { name: /Azul/ })
    expect(within(azul).getAllByText('Agregar')).toHaveLength(2) // talla 30 y 34 no existen en azul
    expect(within(matriz).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(['Color', '30', '32', '34'])
  })

  it('las casillas del administrador llevan a ajustar el stock de esa variante', async () => {
    renderizarApp('/productos/7')
    const enlace = await screen.findByRole('link', { name: /Ajustar el stock, talla 32, negro: 3 unidades, stock bajo/ })
    expect(enlace).toHaveAttribute('href', '/inventario/ajustes?variante=15')
  })

  it('el vendedor ve la matriz sin acciones, sin costo y con "No hay" en las combinaciones que no existen', async () => {
    renderizarApp('/productos/7', { rol: 'vendedor' })
    await screen.findByRole('heading', { name: 'Tallas y colores' })
    const matriz = screen.getByRole('table', { name: /Stock por color y talla/ })
    expect(within(matriz).queryAllByRole('link')).toHaveLength(0)
    expect(within(matriz).getAllByText('No hay')).toHaveLength(2)
    expect(screen.queryByText(/Costo de compra/)).not.toBeInTheDocument()
  })

  it('un color desconocido sale en texto y con tono neutro', async () => {
    const api = crearApiFalsa()
    api.datos.variantes.push({ id: 99, sku: 'JEAN-36-EXT', producto_id: 7, talla: '36', color: 'color raro', stock: 2, stock_minimo: 1 })
    renderizarApp('/productos/7', { api })
    const matriz = await screen.findByRole('table', { name: /Stock por color y talla/ })
    const fila = within(matriz).getByRole('row', { name: /Color raro/ })
    expect(fila.querySelector('.muestra').style.background).toMatch(/169, 180, 203|#a9b4cb/i)
  })

  it('en tienda suma las unidades de las variantes que devolvió la API', async () => {
    renderizarApp('/productos/7')
    expect(await screen.findByText('18 unidades')).toBeInTheDocument()
  })
})

describe('menú de celular y prendas de la lista', () => {
  it('el botón Menú abre y cierra el panel, con Escape devuelve el foco y navegar lo cierra', async () => {
    const { usuario } = renderizarApp('/productos')
    const boton = await screen.findByRole('button', { name: 'Menú' })
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(boton).toHaveAttribute('aria-controls', 'menu-panel')
    const panel = document.getElementById('menu-panel')
    expect(panel).not.toHaveClass('abierto')
    await usuario.click(boton)
    expect(boton).toHaveAttribute('aria-expanded', 'true')
    expect(panel).toHaveClass('abierto')
    expect(within(panel).getByText('Ana Pérez')).toBeInTheDocument()
    expect(within(panel).getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
    await usuario.keyboard('{Escape}')
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    await usuario.click(boton)
    await usuario.click(within(panel).getByRole('link', { name: 'Compras' }))
    await screen.findByRole('heading', { name: 'Compras', level: 1 })
    expect(screen.getByRole('button', { name: 'Menú' })).toHaveAttribute('aria-expanded', 'false')
  })

  it('el vendedor, con un solo enlace, usa el mismo botón', async () => {
    renderizarApp('/productos', { rol: 'vendedor' })
    expect(await screen.findByRole('button', { name: 'Menú' })).toHaveAttribute('aria-controls', 'menu-panel')
  })

  it('cada prenda de la lista sale en el primer color de su producto, y en azul mezclilla si no tiene variantes', async () => {
    renderizarApp('/productos')
    await screen.findByRole('link', { name: 'Jean slim' })
    const filas = screen.getAllByRole('row').slice(1)
    expect(filas.length).toBe(8)
    await waitFor(() => expect(document.querySelector('.colores')).not.toBeNull())
    for (const fila of filas) {
      const color = fila.querySelector('.colores li')?.textContent
      expect(fila.querySelector('.ficha svg > path:not([fill="none"])').getAttribute('fill')).toBe(color ? colorDe(color).hex : AZUL_MEZCLILLA)
    }
  })

  it('el tono manda sobre el color de la variante', () => {
    const { container } = render(<Prenda categoria="Camisetas" color="rojo" tono="#112233" />)
    expect(container.querySelector('path[fill="#112233"]')).not.toBeNull()
  })
})
