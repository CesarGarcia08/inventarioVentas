import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import App from '../App.jsx'
import { renderizarApp } from '../pruebas/ayudas.jsx'
import { instalarFetchFalso } from '../pruebas/fetchFalso.js'

const menu = () => screen.getByRole('navigation', { name: 'Menú principal' })

describe('sesión: cierre manual y vencimiento', () => {
  it('al cerrar sesión a mano, el siguiente usuario entra a Productos y no a la última dirección', async () => {
    const { usuario } = renderizarApp('/compras')
    await screen.findByRole('heading', { name: 'Compras', level: 1 })
    await usuario.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    await usuario.type(screen.getByLabelText('Correo electrónico'), 'vendedor@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-2')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Productos', level: 1 })).toBeInTheDocument()
    expect(screen.queryByText(/solo para administradores/)).not.toBeInTheDocument()
  })

  it('un 401 a mitad de sesión vuelve al inicio con aviso y, al entrar, conserva el destino', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/compras$/, api.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'), 1)
    const { usuario } = renderizarApp('/compras', { api })
    expect(await screen.findByText(/Tu sesión venció/)).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.token')).toBeNull()
    await usuario.type(screen.getByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Compras', level: 1 })).toBeInTheDocument()
  })

  it('un 401 en una acción (guardar) también cierra la sesión', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/categorias', { api })
    await screen.findByRole('row', { name: /Jeans/ })
    api.forzar('POST', /^\/categorias$/, api.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'))
    await usuario.type(screen.getByLabelText('Nombre de la nueva categoría'), 'Nueva')
    await usuario.click(screen.getByRole('button', { name: 'Agregar categoría' }))
    expect(await screen.findByText(/Tu sesión venció/)).toBeInTheDocument()
  })

  it('un usuario desactivado (403 USUARIO_INACTIVO) cierra la sesión con su aviso', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/productos$/, api.error(403, 'USUARIO_INACTIVO', 'El usuario está desactivado.'), 1)
    renderizarApp('/productos', { api })
    expect(await screen.findByText(/Tu usuario fue desactivado/)).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.token')).toBeNull()
  })

  it('un token guardado de un usuario desactivado también se rechaza al recargar', async () => {
    renderizarApp('/productos', { rol: null })
    await screen.findByRole('heading', { name: 'Iniciar sesión' })
    cleanup()
    sessionStorage.setItem('percha.token', 'token-inactivo')
    render(<MemoryRouter initialEntries={['/productos']}><App /></MemoryRouter>)
    expect(await screen.findByText(/Tu usuario fue desactivado/)).toBeInTheDocument()
  })

  it('un usuario desactivado que intenta iniciar sesión ve el error y no se le cierra nada', async () => {
    const api = crearApiFalsa()
    api.forzar('POST', /^\/auth\/login$/, api.error(403, 'USUARIO_INACTIVO', 'El usuario está desactivado.'))
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null, api })
    await usuario.type(await screen.findByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El usuario está desactivado.')
    expect(screen.queryByText(/Tu sesión se cerró/)).not.toBeInTheDocument()
  })

  it('mientras se comprueba la sesión se ve la marca y un indicador, no un texto suelto', async () => {
    const api = crearApiFalsa()
    const falso = instalarFetchFalso(api)
    sessionStorage.setItem('percha.token', 'token-admin')
    const original = falso.fetch.getMockImplementation()
    falso.fetch.mockImplementation((url, op) => (url === '/api/auth/yo' ? new Promise(() => {}) : original(url, op)))
    render(<MemoryRouter initialEntries={['/productos']}><App /></MemoryRouter>)
    const estado = await screen.findByRole('status')
    expect(within(estado).getByText('Percha')).toBeInTheDocument()
    expect(estado).toHaveTextContent('Comprobando tu sesión…')
    expect(estado.querySelector('.indicador')).not.toBeNull()
  })
})

describe('filtros sincronizados con la URL', () => {
  it('Productos: al pulsar el menú el formulario se limpia', async () => {
    const { usuario } = renderizarApp('/productos?q=jean')
    const campo = await screen.findByLabelText('Buscar por nombre')
    expect(campo).toHaveValue('jean')
    await usuario.click(within(menu()).getByRole('link', { name: 'Productos' }))
    await waitFor(() => expect(screen.getByLabelText('Buscar por nombre')).toHaveValue(''))
    expect(await screen.findByRole('link', { name: 'Blusa de lino' })).toBeInTheDocument()
  })

  it('Movimientos: tipo y fechas vuelven a lo que dice la URL', async () => {
    const { usuario } = renderizarApp('/inventario/movimientos?tipo=venta&desde=2026-12-01')
    expect(await screen.findByLabelText('Tipo de movimiento')).toHaveValue('venta')
    expect(screen.getByLabelText('Desde')).toHaveValue('2026-12-01')
    await usuario.click(within(menu()).getByRole('link', { name: 'Movimientos' }))
    await waitFor(() => expect(screen.getByLabelText('Tipo de movimiento')).toHaveValue(''))
    expect(screen.getByLabelText('Desde')).toHaveValue('')
  })

  it('Proveedores y Compras muestran los filtros de la URL', async () => {
    renderizarApp('/proveedores?activo=false')
    expect(await screen.findByLabelText('Estado')).toHaveValue('false')
    cleanup()
    renderizarApp('/compras?proveedor_id=2&desde=2026-12-01')
    await waitFor(() => expect(screen.getByLabelText('Proveedor')).toHaveValue('2'))
    expect(screen.getByLabelText('Desde')).toHaveValue('2026-12-01')
  })
})

describe('errores locales: foco y anuncio', () => {
  it('Producto: el foco va al primer campo con error', async () => {
    const { usuario } = renderizarApp('/productos/nuevo')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar producto' }))
    await waitFor(() => expect(screen.getByLabelText(/Nombre del producto/)).toHaveFocus())
    expect(screen.getByLabelText(/Nombre del producto/)).toHaveAccessibleDescription('Error: Escribe el nombre del producto.')
  })

  it('Producto: con un 422 del servidor el foco va al campo señalado', async () => {
    const { usuario } = renderizarApp('/productos/nuevo')
    await usuario.type(await screen.findByLabelText(/Nombre del producto/), 'Jean recto')
    await usuario.selectOptions(screen.getByLabelText(/Categoría/), 'Jeans')
    await usuario.type(screen.getByLabelText(/Costo de compra/), '30.00')
    await usuario.type(screen.getByLabelText(/Precio de venta/), '28.00')
    await usuario.click(screen.getByRole('button', { name: 'Guardar producto' }))
    await waitFor(() => expect(screen.getByLabelText(/Precio de venta/)).toHaveFocus())
  })

  it('Inicio de sesión, Proveedor y Variante enfocan su primer error', async () => {
    const { usuario } = renderizarApp('/proveedores/nuevo')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar proveedor' }))
    await waitFor(() => expect(screen.getByLabelText(/Nombre del proveedor/)).toHaveFocus())
    cleanup()
    const dos = renderizarApp('/productos/7/variantes/nueva')
    await dos.usuario.click(await screen.findByRole('button', { name: 'Guardar variante' }))
    await waitFor(() => expect(screen.getByLabelText(/SKU/)).toHaveFocus())
    cleanup()
    const tres = renderizarApp('/iniciar-sesion', { rol: null })
    await tres.usuario.click(await screen.findByRole('button', { name: 'Iniciar sesión' }))
    await waitFor(() => expect(screen.getByLabelText('Correo electrónico')).toHaveFocus())
  })

  it('Compra: el foco va al primer campo con error', async () => {
    const { usuario } = renderizarApp('/compras/nueva')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar compra' }))
    await waitFor(() => expect(screen.getByLabelText(/Proveedor/)).toHaveFocus())
  })

  it('Ajuste: el foco va al primer campo con error', async () => {
    const { usuario } = renderizarApp('/inventario/ajustes')
    await usuario.click(await screen.findByRole('button', { name: 'Guardar ajuste' }))
    await waitFor(() => expect(screen.getByLabelText(/^Variante/)).toHaveFocus())
  })

  it('Categorías: error local al agregar y al renombrar, con foco', async () => {
    const { usuario } = renderizarApp('/categorias')
    await screen.findByRole('row', { name: /Jeans/ })
    await usuario.click(screen.getByRole('button', { name: 'Agregar categoría' }))
    await waitFor(() => expect(screen.getByLabelText('Nombre de la nueva categoría')).toHaveFocus())
    await usuario.click(screen.getByRole('button', { name: 'Renombrar Blusas' }))
    const campo = screen.getByLabelText('Nuevo nombre de Blusas')
    await usuario.clear(campo)
    await usuario.click(screen.getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(campo).toHaveFocus())
    expect(campo).toHaveAccessibleDescription('Error: Escribe el nuevo nombre de Blusas.')
  })
})

describe('doble envío real', () => {
  it('dos "submit" seguidos mientras la primera solicitud sigue en curso envían una sola vez', async () => {
    const { api, fetch } = renderizarApp('/categorias')
    const original = fetch.getMockImplementation()
    let liberar
    fetch.mockImplementation((url, op) =>
      op?.method === 'POST' ? new Promise((r) => { liberar = () => r(original(url, op)) }) : original(url, op),
    )
    await screen.findByRole('row', { name: /Jeans/ })
    await userEvent.type(screen.getByLabelText('Nombre de la nueva categoría'), 'Nueva')
    const formulario = screen.getByLabelText('Nombre de la nueva categoría').closest('form')
    fireEvent.submit(formulario)
    fireEvent.submit(formulario)
    fireEvent.submit(formulario)
    liberar()
    await screen.findByText('Categoría «Nueva» agregada.')
    expect(api.solicitudes.filter((s) => s.metodo === 'POST' && s.ruta === '/categorias')).toHaveLength(1)
  })
})

describe('página fuera de rango', () => {
  it('con datos pero sin esa página, ofrece ir a la última', async () => {
    const api = crearApiFalsa()
    for (let i = 0; i < 25; i += 1) api.datos.productos.push({ id: 100 + i, nombre: `Prenda ${i}`, descripcion: null, categoria_id: 1, precio_venta: '10.00', precio_costo: '5.00', activo: true })
    const { usuario } = renderizarApp('/productos?pagina=9', { api })
    expect(await screen.findByRole('heading', { name: 'Esa página ya no existe' })).toBeInTheDocument()
    expect(screen.queryByText('Todavía no hay productos')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a la última página' })).toHaveAttribute('href', '/productos?pagina=2')
    await usuario.click(screen.getByRole('link', { name: 'Ir a la última página' }))
    expect(await screen.findByText('Mostrando 21 a 33 de 33 productos')).toBeInTheDocument()
  })

  it.each(['/proveedores?pagina=5', '/compras?pagina=5', '/inventario/movimientos?pagina=5'])('%s también', async (ruta) => {
    renderizarApp(ruta)
    expect(await screen.findByRole('heading', { name: 'Esa página ya no existe' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a la última página' })).toHaveAttribute('href', ruta.split('?')[0])
  })
})

describe('ajuste: stock refrescado y tope de variantes', () => {
  it('tras un 409 por stock, el stock mostrado se actualiza', async () => {
    const { usuario, api } = renderizarApp('/inventario/ajustes?variante=15')
    expect(await screen.findByText(/Stock actual de JEAN-32-NEG/)).toHaveTextContent('3 unidades')
    api.datos.variantes.find((v) => v.id === 15).stock = 1 // otra persona vendió mientras tanto
    await usuario.type(screen.getByLabelText(/Cantidad que sale/), '2')
    await usuario.type(screen.getByLabelText(/Motivo/), 'Se perdieron')
    await usuario.click(screen.getByRole('button', { name: 'Guardar ajuste' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('JEAN-32-NEG: pediste 2 y hay 1.')
    await waitFor(() => expect(screen.getByText(/Stock actual de JEAN-32-NEG/)).toHaveTextContent('1 unidad'))
  })

  it('si hay más de 1000 variantes avisa que la lista está cortada', async () => {
    const api = crearApiFalsa()
    for (let i = 0; i < 1005; i += 1) api.datos.variantes.push({ id: 1000 + i, sku: `MAS-${String(i).padStart(4, '0')}`, producto_id: 7, talla: 'U', color: 'x', stock: 1, stock_minimo: 0 })
    renderizarApp('/inventario/ajustes', { api })
    expect(await screen.findByText(/solo las primeras 1000 de 1011/)).toBeInTheDocument()
  })

  it('con menos del tope no hay aviso', async () => {
    renderizarApp('/inventario/ajustes')
    await screen.findByLabelText(/^Variante/)
    expect(screen.queryByText(/solo las primeras/)).not.toBeInTheDocument()
  })
})

describe('tablas como tarjetas', () => {
  it('cada celda lleva la etiqueta de su columna y los roles de tabla siguen presentes', async () => {
    renderizarApp('/productos')
    const fila = await screen.findByRole('row', { name: /Jean slim/ })
    const celdas = within(fila).getAllByRole('cell')
    await waitFor(() => expect(celdas.map((c) => c.getAttribute('data-etiqueta'))).toEqual(['Categoría', 'Precio de venta', 'Costo de compra', 'Estado']))
    expect(within(fila).getByRole('rowheader')).toHaveAttribute('data-etiqueta', 'Producto')
    expect(screen.getByRole('table')).toBeInTheDocument()
  })

  it('las acciones de una variante quedan rotuladas', async () => {
    renderizarApp('/productos/7')
    const fila = await screen.findByRole('row', { name: /JEAN-32-NEG/ })
    const celdas = within(fila).getAllByRole('cell')
    await waitFor(() => expect(celdas.at(-1)).toHaveAttribute('data-etiqueta', 'Acciones'))
    expect(celdas.at(-2)).toHaveAttribute('data-etiqueta', 'Situación')
  })
})
