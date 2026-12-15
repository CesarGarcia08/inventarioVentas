import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { ErrorApi } from '../api/cliente.js'
import { AvisoError } from '../componentes/Aviso.jsx'
import LimiteErrores from '../componentes/LimiteErrores.jsx'
import { renderizarApp } from '../pruebas/ayudas.jsx'
import { variantes as servicioVariantes } from '../api/servicios.js'
import { instalarFetchFalso } from '../pruebas/fetchFalso.js'

const variante = (id, talla, color, extra = {}) => ({ id, sku: `X-${id}`, producto_id: 1, talla, color, stock: 4, stock_minimo: 1, ...extra })

describe('matriz de stock', () => {
  it('compara tallas y colores sin distinguir mayúsculas ni espacios y muestra la primera grafía', async () => {
    const api = crearApiFalsa()
    api.datos.variantes.push(variante(201, 'M', 'rojo'), variante(202, 'm ', 'Rojo'), variante(203, 'L', 'rojo'))
    renderizarApp('/productos/1', { api })
    const matriz = await screen.findByRole('table', { name: /Stock por color y talla/ })
    expect(within(matriz).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(['Color', 'M', 'L']) // una sola columna M
    expect(within(matriz).getAllByRole('row')).toHaveLength(2) // encabezado y un solo color: "rojo" y "Rojo" son el mismo
    // Dos variantes distintas en la misma casilla: se ven las dos, ninguna queda oculta.
    const filaRojo = within(matriz).getByRole('row', { name: /Rojo/i })
    expect(within(filaRojo).getAllByRole('link', { name: /Ajustar el stock, talla/ })).toHaveLength(3)
  })

  it('con 12 tallas la tarjeta se desplaza por dentro y usa un ancho mínimo por columna', async () => {
    const api = crearApiFalsa()
    const tallas = ['XS', 'S', 'M', 'L', 'XL', 'XXL', '28', '30', '32', '34', '36', '38']
    tallas.forEach((t, i) => api.datos.variantes.push(variante(300 + i, t, 'negro')))
    renderizarApp('/productos/1', { api })
    const matriz = await screen.findByRole('table', { name: /Stock por color y talla/ })
    expect(matriz.style.getPropertyValue('--n')).toBe('12')
    const region = matriz.closest('.matriz')
    expect(region).toHaveAttribute('tabindex', '0')
    expect(region).toHaveAttribute('role', 'region')
    expect(within(matriz).getAllByRole('columnheader').map((c) => c.textContent).slice(1)).toEqual(['28', '30', '32', '34', '36', '38', 'XS', 'S', 'M', 'L', 'XL', 'XXL'])
  })

  it('los roles de tabla están escritos de forma explícita en la matriz y en las tablas de tarjetas', async () => {
    renderizarApp('/productos/7')
    const matriz = await screen.findByRole('table', { name: /Stock por color y talla/ })
    await waitFor(() => expect(matriz.querySelector('tbody td')).toHaveAttribute('role', 'cell'))
    expect(matriz).toHaveAttribute('role', 'table')
    expect(matriz.querySelector('thead')).toHaveAttribute('role', 'rowgroup')
    expect(matriz.querySelector('tbody tr')).toHaveAttribute('role', 'row')
    expect(matriz.querySelector('thead th')).toHaveAttribute('role', 'columnheader')
    expect(matriz.querySelector('tbody th')).toHaveAttribute('role', 'rowheader')
    const variantes = screen.getByRole('region', { name: 'Variantes de Jean slim' }).querySelector('table')
    await waitFor(() => expect(variantes.querySelector('tbody tr')).toHaveAttribute('role', 'row'))
    expect(variantes.querySelector('tbody th')).toHaveAttribute('role', 'rowheader')
    expect(variantes.querySelector('tbody td')).toHaveAttribute('role', 'cell')
  })
})

describe('borrador de la compra', () => {
  async function escribir(usuario) {
    await usuario.selectOptions(await screen.findByLabelText(/Proveedor/), 'Textiles del Istmo')
    await usuario.type(screen.getByLabelText('Número de documento'), 'F-0777')
    await usuario.selectOptions(screen.getByLabelText('Variante del artículo 1'), 'Jean slim, 34 negro (JEAN-34-NEG)')
    await usuario.clear(screen.getByLabelText('Cantidad del artículo 1'))
    await usuario.type(screen.getByLabelText('Cantidad del artículo 1'), '7')
  }

  it('si la sesión vence al guardar, al volver se recupera lo escrito con un aviso, y se borra al guardar', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/compras/nueva', { api })
    await escribir(usuario)
    api.forzar('POST', /^\/compras$/, api.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'), 1)
    await usuario.click(screen.getByRole('button', { name: 'Guardar compra' }))
    expect(await screen.findByText(/Tu sesión venció/)).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.borrador.compra.1')).not.toBeNull()

    await usuario.type(screen.getByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByText('Recuperamos lo que habías escrito')).toBeInTheDocument()
    expect(screen.getByLabelText(/Proveedor/)).toHaveValue('4')
    expect(screen.getByLabelText('Número de documento')).toHaveValue('F-0777')
    expect(screen.getByLabelText('Cantidad del artículo 1')).toHaveValue(7)

    await usuario.click(screen.getByRole('button', { name: 'Guardar compra' }))
    expect(await screen.findByText('Compra guardada')).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.borrador.compra.1')).toBeNull()
  })

  it('cancelar borra el borrador', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await escribir(usuario)
    await waitFor(() => expect(sessionStorage.getItem('percha.borrador.compra.1')).not.toBeNull())
    await usuario.click(screen.getByRole('link', { name: 'Cancelar' }))
    expect(sessionStorage.getItem('percha.borrador.compra.1')).toBeNull()
  })

  it('cerrar sesión a mano borra el borrador', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await escribir(usuario)
    await waitFor(() => expect(sessionStorage.getItem('percha.borrador.compra.1')).not.toBeNull())
    await usuario.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    await screen.findByRole('heading', { name: 'Iniciar sesión' })
    expect(sessionStorage.getItem('percha.borrador.compra.1')).toBeNull()
  })

  it('el borrador de otra persona nunca se ve', async () => {
    renderizarApp('/productos', { rol: null })
    cleanup()
    sessionStorage.setItem('percha.borrador.compra.99', JSON.stringify({ encabezado: { proveedor_id: '2', numero_documento: 'SECRETO', notas: '' }, filas: [{ variante_id: '11', cantidad: '3', costo_unitario: '1.00' }] }))
    renderizarApp('/compras/nueva')
    expect(await screen.findByLabelText('Número de documento')).toHaveValue('')
    expect(screen.queryByText('Recuperamos lo que habías escrito')).not.toBeInTheDocument()
  })

  it('un borrador dañado se ignora', async () => {
    renderizarApp('/productos', { rol: null })
    cleanup()
    sessionStorage.setItem('percha.borrador.compra.1', '{no es json')
    renderizarApp('/compras/nueva')
    expect(await screen.findByLabelText('Número de documento')).toHaveValue('')
  })
})

describe('errores y avisos', () => {
  it('un 404 con recurso dice qué ya no existe', () => {
    const error = new ErrorApi({ estado: 404, codigo: 'NO_ENCONTRADO', mensaje: 'El recurso no existe.', detalle: { recurso: 'variante', id: 77 } })
    render(<AvisoError error={error} titulo="No se guardó" />)
    expect(screen.getByRole('alert')).toHaveTextContent('La variante n.º 77 no existe o ya no está disponible.')
    expect(screen.queryByText('El recurso no existe.')).not.toBeInTheDocument()
  })

  it('el límite de errores muestra un mensaje y un botón para recargar', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const recargar = vi.fn()
    vi.stubGlobal('location', { ...window.location, reload: recargar })
    function Roto() {
      throw new Error('boom')
    }
    const usuario = userEvent.setup()
    render(<LimiteErrores><Roto /></LimiteErrores>)
    expect(screen.getByRole('alert')).toHaveTextContent('Algo salió mal en esta pantalla')
    await usuario.click(screen.getByRole('button', { name: 'Recargar la página' }))
    expect(recargar).toHaveBeenCalled()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('si no cargan las categorías, Productos lo avisa', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/categorias$/, api.error(500, 'ERROR_INTERNO', 'Ocurrió un error inesperado.'))
    renderizarApp('/productos', { api })
    expect(await screen.findByText('No se pudieron cargar las categorías')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Jean slim' })).toBeInTheDocument() // la lista sigue funcionando
  })

  it('editar una variante con una talla y color que ya existen muestra el error en la talla', async () => {
    const { usuario } = renderizarApp('/variantes/15/editar') // JEAN-32-NEG
    const talla = await screen.findByLabelText(/Talla/)
    await usuario.clear(talla)
    await usuario.type(talla, '30') // ya existe JEAN-30-NEG negro
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(screen.getByLabelText(/Talla/)).toHaveAttribute('aria-invalid', 'true'))
    expect(screen.getByRole('alert')).toHaveTextContent('Ya existe esa talla y color para el producto.')
  })

  it('la búsqueda de variantes también encuentra por nombre de producto', async () => {
    instalarFetchFalso(crearApiFalsa())
    sessionStorage.setItem('percha.token', 'token-admin')
    const { configurarCliente } = await import('../api/cliente.js')
    configurarCliente({ obtenerToken: () => 'token-admin' })
    const respuesta = await servicioVariantes.listar({ q: 'jean' })
    expect(respuesta.items.length).toBe(4)
    expect((await servicioVariantes.listar({ q: 'camiseta' })).items.length).toBe(2)
  })
})

describe('detalles de la URL y de la pantalla', () => {
  it('la pestaña del navegador lleva el nombre de la pantalla', async () => {
    renderizarApp('/productos')
    await screen.findByRole('link', { name: 'Jean slim' })
    await waitFor(() => expect(document.title).toBe('Productos · Percha'))
    cleanup()
    renderizarApp('/productos/7')
    await screen.findByRole('heading', { name: /Jean slim/, level: 1 })
    await waitFor(() => expect(document.title).toBe('Jean slim · Percha'))
    cleanup()
    renderizarApp('/inventario/movimientos')
    await screen.findByRole('row', { name: /Venta #92/ })
    await waitFor(() => expect(document.title).toBe('Movimientos de inventario · Percha'))
    cleanup()
    renderizarApp('/iniciar-sesion', { rol: null })
    await screen.findByRole('heading', { name: 'Iniciar sesión' })
    await waitFor(() => expect(document.title).toBe('Iniciar sesión · Percha'))
  })

  it.each(['abc', '-3', '2.5', '0', '99999999'])('una página inválida (?pagina=%s) se trata como la 1', async (valor) => {
    const { api } = renderizarApp(`/productos?pagina=${valor}`)
    await screen.findByRole('link', { name: 'Jean slim' })
    expect(api.solicitudes.filter((s) => s.ruta === '/productos').at(-1).consulta.pagina).toBe('1')
  })

  it('una variante inválida en la dirección de Ajustar inventario se ignora', async () => {
    const { usuario, api } = renderizarApp('/inventario/ajustes?variante=abc')
    const select = await screen.findByLabelText(/^Variante/)
    expect(select).toHaveValue('')
    await usuario.type(screen.getByLabelText(/Cantidad que sale/), '1')
    await usuario.type(screen.getByLabelText(/Motivo/), 'x')
    await usuario.click(screen.getByRole('button', { name: 'Guardar ajuste' }))
    expect(screen.getByText('Error: Elige una variante.')).toBeInTheDocument()
    expect(api.solicitudes.some((s) => s.metodo === 'POST')).toBe(false)
    cleanup()
    renderizarApp('/inventario/ajustes?variante=99999')
    expect(await screen.findByLabelText(/^Variante/)).toHaveValue('')
  })

  it('al cambiar de página no se pierde lo que se escribió en un filtro', async () => {
    const api = crearApiFalsa()
    for (let i = 0; i < 25; i += 1) api.datos.productos.push({ id: 100 + i, nombre: `Prenda ${i}`, descripcion: null, categoria_id: 1, precio_venta: '10.00', precio_costo: '5.00', activo: true })
    const { usuario } = renderizarApp('/productos', { api })
    const buscar = await screen.findByLabelText('Buscar por nombre')
    await usuario.type(buscar, 'algo sin enviar')
    await usuario.click(await screen.findByRole('link', { name: 'Ir a la página 2' }))
    await screen.findByText(/Mostrando 21 a 33/)
    expect(screen.getByLabelText('Buscar por nombre')).toHaveValue('algo sin enviar')
  })

  it('el botón Ver / Ocultar no usa aria-pressed (el texto ya dice qué hace)', async () => {
    renderizarApp('/iniciar-sesion', { rol: null })
    const boton = await screen.findByRole('button', { name: /Ver la contraseña/ })
    expect(boton).not.toHaveAttribute('aria-pressed')
  })
})
