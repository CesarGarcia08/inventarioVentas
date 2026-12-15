import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

afterEach(() => vi.restoreAllMocks())

describe('lista de productos', () => {
  it('el administrador ve el estado, con el inactivo marcado, y ninguna columna de costo', async () => {
    renderizarApp('/productos')
    expect(await screen.findByRole('link', { name: 'Jean slim' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Estado' })).toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: /costo/i })).not.toBeInTheDocument()
    expect(screen.queryByText('B/. 22.00')).not.toBeInTheDocument() // el costo del jean ya no está en la lista
    const fila = screen.getByRole('row', { name: /Gorra de lana/ })
    expect(within(fila).getByText('Inactivo')).toBeInTheDocument()
    expect(screen.getByText(/8 en total/)).toBeInTheDocument()
  })

  it('muestra el estado de carga mientras espera', async () => {
    const api = crearApiFalsa()
    const { fetch } = renderizarApp('/productos', { api })
    const original = fetch.getMockImplementation()
    fetch.mockImplementation((url, op) => (url.startsWith('/api/productos') ? new Promise(() => {}) : original(url, op)))
    await waitFor(() => expect(screen.getAllByRole('status').map((e) => e.textContent).join(' ')).toMatch(/Cargando productos…/))
  })

  it('filtra con la API: búsqueda, categoría y estado van como parámetros', async () => {
    const { usuario, api } = renderizarApp('/productos')
    await screen.findByRole('link', { name: 'Jean slim' })
    await usuario.type(screen.getByLabelText('Buscar por nombre'), 'jean')
    await usuario.selectOptions(screen.getByLabelText('Categoría'), 'Jeans')
    await usuario.click(screen.getByRole('button', { name: 'Buscar' }))
    await waitFor(() => expect(screen.queryByRole('link', { name: 'Blusa de lino' })).not.toBeInTheDocument())
    await usuario.click(screen.getByRole('link', { name: 'Activos' })) // la pestaña conserva la búsqueda y la categoría
    await waitFor(() => expect(screen.getByRole('link', { name: 'Activos' })).toHaveAttribute('aria-current', 'true'))
    const ultima = api.solicitudes.filter((s) => s.ruta === '/productos').at(-1)
    expect(ultima.consulta).toMatchObject({ q: 'jean', categoria_id: '6', activo: 'true', pagina: '1', tamano: '20' })
  })

  it('sin resultados muestra el estado vacío con la palabra buscada', async () => {
    const { usuario } = renderizarApp('/productos?q=chaleco')
    expect(await screen.findByRole('heading', { name: 'No hay productos que coincidan con «chaleco»' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Crear este producto' })).toBeInTheDocument()
    await usuario.click(screen.getAllByRole('button', { name: 'Quitar filtros' })[0])
    expect(await screen.findByRole('link', { name: 'Jean slim' })).toBeInTheDocument()
  })

  it('el estado vacío del vendedor no ofrece crear productos', async () => {
    renderizarApp('/productos?q=chaleco', { rol: 'vendedor' })
    await screen.findByRole('heading', { name: /No hay productos que coincidan/ })
    expect(screen.queryByRole('link', { name: /Crear este producto|Nuevo producto/ })).not.toBeInTheDocument()
  })

  it('pagina con los datos de la API', async () => {
    const api = crearApiFalsa()
    for (let i = 0; i < 25; i += 1) {
      api.datos.productos.push({ id: 100 + i, nombre: `Prenda ${String(i).padStart(2, '0')}`, descripcion: null, categoria_id: 1, precio_venta: '10.00', precio_costo: '5.00', activo: true })
    }
    const { usuario } = renderizarApp('/productos', { api })
    expect(await screen.findByText('Mostrando 1 a 20 de 33 productos')).toBeInTheDocument()
    await usuario.click(screen.getByRole('link', { name: 'Ir a la página 2' }))
    expect(await screen.findByText('Mostrando 21 a 33 de 33 productos')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Página 2, página actual' })).toHaveAttribute('aria-current', 'page')
  })

  it('un error de la API se muestra con su mensaje y se puede reintentar', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/productos$/, api.error(500, 'ERROR_INTERNO', 'Ocurrió un error inesperado.'), 1)
    const { usuario } = renderizarApp('/productos', { api })
    expect(await screen.findByRole('alert')).toHaveTextContent('Ocurrió un error inesperado.')
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByRole('link', { name: 'Jean slim' })).toBeInTheDocument()
  })

  it('con el servidor caído avisa que no hay conexión', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/productos$/, 'caida')
    renderizarApp('/productos', { api })
    expect(await screen.findByText('No se pudo conectar con el servidor')).toBeInTheDocument()
  })
})

describe('detalle de producto', () => {
  it('el administrador ve variantes con su situación y acciones, y no el costo', async () => {
    renderizarApp('/productos/7')
    expect(await screen.findByRole('heading', { name: /Jean slim/, level: 1 })).toBeInTheDocument()
    expect(screen.getByText('B/. 45.50')).toBeInTheDocument() // el precio de venta sí
    expect(screen.queryByText(/costo/i)).not.toBeInTheDocument()
    expect(screen.queryByText('B/. 22.00')).not.toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /JEAN-32-NEG/ })).getByText('Stock bajo')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /JEAN-34-NEG/ })).getByText('Agotado')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /JEAN-30-NEG/ })).getByText('Stock suficiente')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Editar la variante JEAN-30-NEG' })).toHaveAttribute('href', '/variantes/13/editar')
    expect(screen.getByRole('link', { name: 'Ajustar el stock de JEAN-30-NEG' })).toHaveAttribute('href', '/inventario/ajustes?variante=13')
  })

  it('desactiva y vuelve a activar el producto', async () => {
    const { usuario, api } = renderizarApp('/productos/7')
    await usuario.click(await screen.findByRole('button', { name: 'Desactivar producto' }))
    expect(await screen.findByRole('button', { name: 'Activar producto' })).toBeInTheDocument()
    expect(api.datos.productos.find((p) => p.id === 7).activo).toBe(false)
  })

  it('un producto sin variantes lo dice', async () => {
    renderizarApp('/productos/1')
    expect(await screen.findByText('Este producto todavía no tiene variantes.')).toBeInTheDocument()
  })

  it('un producto que no existe muestra el 404 de la API', async () => {
    renderizarApp('/productos/999')
    expect(await screen.findByRole('alert')).toHaveTextContent('El producto n.º 999 no existe o ya no está disponible.')
  })
})

describe('formulario de producto', () => {
  async function llenar(usuario, { nombre = 'Jean recto', costo = '30.00', venta = '48.00' } = {}) {
    await usuario.type(await screen.findByLabelText(/Nombre del producto/), nombre)
    await usuario.selectOptions(screen.getByLabelText(/Categoría/), 'Jeans')
    await usuario.type(screen.getByLabelText(/Costo de compra/), costo)
    await usuario.type(screen.getByLabelText(/Precio de venta/), venta)
  }

  it('el costo se escribe aquí y el formulario aclara que es por unidad, con un ejemplo', async () => {
    renderizarApp('/productos/nuevo')
    const costo = await screen.findByLabelText(/Costo de compra/)
    expect(costo).toHaveAccessibleDescription('Costo por unidad. Si pagaste B/. 264.00 por 12, escribe 22.00.')
  })

  it('crea el producto, manda el dinero como texto y abre su detalle', async () => {
    const { usuario, api } = renderizarApp('/productos/nuevo')
    await llenar(usuario)
    await usuario.click(screen.getByRole('button', { name: 'Guardar producto' }))
    expect(await screen.findByRole('heading', { name: /Jean recto/, level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Producto guardado.')).toBeInTheDocument()
    const envio = api.solicitudes.find((s) => s.metodo === 'POST' && s.ruta === '/productos')
    expect(envio.cuerpo).toEqual({ nombre: 'Jean recto', descripcion: null, categoria_id: 6, precio_costo: '30.00', precio_venta: '48.00' })
  })

  it('lleva el 422 al campo: aria-invalid, mensaje asociado y lo escrito se conserva', async () => {
    const { usuario } = renderizarApp('/productos/nuevo')
    await llenar(usuario, { venta: '28.00' })
    await usuario.click(screen.getByRole('button', { name: 'Guardar producto' }))
    const campo = await screen.findByLabelText(/Precio de venta/)
    await waitFor(() => expect(campo).toHaveAttribute('aria-invalid', 'true'))
    expect(campo).toHaveAccessibleDescription('Error: No puede ser menor que el precio de costo.')
    expect(campo).toHaveValue('28.00')
    expect(screen.getByLabelText(/Nombre del producto/)).toHaveValue('Jean recto')
    expect(screen.getByRole('alert')).toHaveTextContent('Los datos enviados no son válidos.')
  })

  it('pide los obligatorios sin llamar a la API', async () => {
    const { usuario, api } = renderizarApp('/productos/nuevo')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar producto' }))
    expect(screen.getByText('Error: Escribe el nombre del producto.')).toBeInTheDocument()
    expect(screen.getByText('Error: Elige una categoría.')).toBeInTheDocument()
    expect(api.solicitudes.some((s) => s.metodo === 'POST')).toBe(false)
  })

  it('no envía dos veces mientras la primera solicitud sigue en curso', async () => {
    const { usuario, api, fetch } = renderizarApp('/productos/nuevo')
    const original = fetch.getMockImplementation()
    let liberar
    fetch.mockImplementation((url, op) =>
      op?.method === 'POST' ? new Promise((r) => { liberar = () => r(original(url, op)) }) : original(url, op),
    )
    await llenar(usuario)
    await usuario.click(screen.getByRole('button', { name: 'Guardar producto' }))
    const boton = await screen.findByRole('button', { name: 'Guardando…' })
    expect(boton).toBeDisabled()
    await usuario.click(boton)
    liberar()
    await screen.findByRole('heading', { name: /Jean recto/, level: 1 })
    expect(api.solicitudes.filter((s) => s.metodo === 'POST' && s.ruta === '/productos')).toHaveLength(1)
  })

  it('edita un producto existente con sus valores', async () => {
    const { usuario, api } = renderizarApp('/productos/7/editar')
    const venta = await screen.findByLabelText(/Precio de venta/)
    expect(venta).toHaveValue('45.50')
    expect(screen.getByLabelText(/Costo de compra/)).toHaveValue('22.00')
    await usuario.clear(venta)
    await usuario.type(venta, '49.90')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    expect(api.datos.productos.find((p) => p.id === 7).precio_venta).toBe('49.90')
  })
})

describe('categorías', () => {
  it('lista, agrega, rechaza repetidas y renombra', async () => {
    const { usuario } = renderizarApp('/categorias')
    expect(await screen.findByRole('row', { name: /Jeans/ })).toBeInTheDocument()
    const campo = screen.getByLabelText('Nombre de la nueva categoría')
    await usuario.type(campo, 'jeans')
    await usuario.click(screen.getByRole('button', { name: 'Agregar categoría' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Ya existe una categoría con ese nombre.')
    expect(campo).toHaveAttribute('aria-invalid', 'true')

    await usuario.clear(campo)
    await usuario.type(campo, 'Pantalones')
    await usuario.click(screen.getByRole('button', { name: 'Agregar categoría' }))
    expect(await screen.findByRole('row', { name: /Pantalones/ })).toBeInTheDocument()
    expect(screen.getByText('Categoría «Pantalones» agregada.')).toBeInTheDocument()

    await usuario.click(screen.getByRole('button', { name: 'Renombrar Pantalones' }))
    const nuevo = screen.getByLabelText('Nuevo nombre de Pantalones')
    await usuario.clear(nuevo)
    await usuario.type(nuevo, 'Jeans')
    await usuario.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText(/Ya existe una categoría con ese nombre\./)).toBeInTheDocument()
    await usuario.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByRole('button', { name: 'Renombrar Pantalones' })).toBeInTheDocument()
  })
})

describe('formulario de variante', () => {
  it('crea una variante con stock inicial y vuelve al producto', async () => {
    const { usuario, api } = renderizarApp('/productos/7/variantes/nueva')
    await usuario.type(await screen.findByLabelText(/SKU/), ' jean-36-neg ')
    await usuario.type(screen.getByLabelText(/Talla/), '36')
    await usuario.type(screen.getByLabelText(/Color/), 'negro')
    await usuario.clear(screen.getByLabelText('Stock inicial (opcional)'))
    await usuario.type(screen.getByLabelText('Stock inicial (opcional)'), '4')
    await usuario.click(screen.getByRole('button', { name: 'Guardar variante' }))
    expect(await screen.findByText('Variante guardada.')).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /JEAN-36-NEG/ })).getAllByRole('cell')[2]).toHaveTextContent('4')
    const envio = api.solicitudes.find((s) => s.ruta === '/productos/7/variantes')
    expect(envio.cuerpo).toEqual({ sku: 'jean-36-neg', talla: '36', color: 'negro', stock_minimo: 0, stock_inicial: 4 })
  })

  it('SKU repetido: error en el campo SKU', async () => {
    const { usuario } = renderizarApp('/productos/7/variantes/nueva')
    await usuario.type(await screen.findByLabelText(/SKU/), 'jean-32-neg')
    await usuario.type(screen.getByLabelText(/Talla/), '38')
    await usuario.type(screen.getByLabelText(/Color/), 'rojo')
    await usuario.click(screen.getByRole('button', { name: 'Guardar variante' }))
    await waitFor(() => expect(screen.getByLabelText(/SKU/)).toHaveAttribute('aria-invalid', 'true'))
    expect(screen.getByRole('alert')).toHaveTextContent('Ya existe una variante con ese SKU.')
  })

  it('combinación repetida de talla y color: error en la talla', async () => {
    const { usuario } = renderizarApp('/productos/7/variantes/nueva')
    await usuario.type(await screen.findByLabelText(/SKU/), 'otro-sku')
    await usuario.type(screen.getByLabelText(/Talla/), '32')
    await usuario.type(screen.getByLabelText(/Color/), 'Negro')
    await usuario.click(screen.getByRole('button', { name: 'Guardar variante' }))
    await waitFor(() => expect(screen.getByLabelText(/Talla/)).toHaveAttribute('aria-invalid', 'true'))
  })

  it('al editar muestra el stock sin permitir cambiarlo y guarda el mínimo', async () => {
    const { usuario, api } = renderizarApp('/variantes/15/editar')
    expect(await screen.findByRole('heading', { name: 'Editar variante JEAN-32-NEG' })).toBeInTheDocument()
    expect(screen.getByText(/Stock actual:/)).toHaveTextContent('3 unidades')
    expect(screen.queryByLabelText(/Stock inicial/)).not.toBeInTheDocument()
    const minimo = screen.getByLabelText('Stock mínimo')
    await usuario.clear(minimo)
    await usuario.type(minimo, '5')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Variante actualizada.')).toBeInTheDocument()
    const envio = api.solicitudes.find((s) => s.metodo === 'PATCH')
    expect(envio.cuerpo).not.toHaveProperty('stock')
    expect(envio.cuerpo.stock_minimo).toBe(5)
  })

  it('rechaza un stock mínimo que no es entero sin llamar a la API', async () => {
    const { usuario, api } = renderizarApp('/productos/7/variantes/nueva')
    await usuario.type(await screen.findByLabelText(/SKU/), 'x-1')
    await usuario.type(screen.getByLabelText(/Talla/), 'M')
    await usuario.type(screen.getByLabelText(/Color/), 'rojo')
    await usuario.clear(screen.getByLabelText('Stock mínimo'))
    await usuario.type(screen.getByLabelText('Stock mínimo'), '-2')
    await usuario.click(screen.getByRole('button', { name: 'Guardar variante' }))
    expect(screen.getByText('Error: Escribe un número entero, 0 o mayor.')).toBeInTheDocument()
    expect(api.solicitudes.some((s) => s.metodo === 'POST')).toBe(false)
  })
})
