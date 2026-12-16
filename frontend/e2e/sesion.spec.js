import { expect, test } from '@playwright/test'
import { abrirMenu, CREDENCIALES, iniciarSesion, prepararApi, sinDesborde, tablasSinCortes, irA, cerrarSesion } from './ayudas.js'

test('el administrador inicia sesión, ve todo su menú y ningún costo en la lista, y cierra sesión', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await abrirMenu(page)
  const menu = page.getByRole('navigation', { name: 'Menú principal' })
  for (const texto of ['Inicio', 'Productos', 'Categorías', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones', 'Proveedores', 'Compras', 'Ajustar inventario', 'Movimientos']) {
    await expect(menu.getByRole('link', { name: texto })).toBeVisible()
  }
  await expect(page.getByRole('columnheader', { name: 'Estado' })).toBeVisible()
  await expect(page.getByRole('columnheader', { name: 'Costo de compra' })).toHaveCount(0) // el costo se ve en el formulario y en las compras
  await expect(page.getByText(CREDENCIALES.administrador.nombre)).toBeVisible()
  await sinDesborde(page)

  await cerrarSesion(page)
  await expect(page).toHaveURL(/\/iniciar-sesion$/)
  await page.goto('/productos')
  await expect(page).toHaveURL(/\/iniciar-sesion$/)
})

test('el vendedor ve catálogo, ventas, devoluciones y promociones, sin costos ni secciones de administración', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'vendedor')
  await abrirMenu(page)
  const menu = page.getByRole('navigation', { name: 'Menú principal' })
  await expect(menu.getByRole('link')).toHaveText(['Inicio', 'Productos', 'Nueva venta', 'Ventas', 'Devoluciones', 'Promociones'])
  await expect(page.getByRole('columnheader', { name: 'Costo de compra' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Nuevo producto' })).toHaveCount(0)
  await expect(page.getByText('Gorra de lana')).toHaveCount(0) // producto inactivo
  await sinDesborde(page)
  await tablasSinCortes(page) // en celular cada fila es una tarjeta: nada queda cortado
  await expect(page.getByText('B/. 45.50')).toBeVisible()

  await page.getByRole('link', { name: 'Jean slim' }).click()
  await expect(page.getByRole('heading', { name: 'Jean slim', level: 1 })).toBeVisible()
  await expect(page.getByText('Costo de compra')).toHaveCount(0)
  await expect(page.getByRole('link', { name: /Editar|Ajustar/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Desactivar/ })).toHaveCount(0)
})

test('el vendedor no entra a las secciones de administrador escribiendo la dirección', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'vendedor')
  for (const ruta of ['/compras', '/proveedores', '/inventario/movimientos', '/inventario/ajustes', '/productos/nuevo', '/categorias', '/promociones/nueva', '/vendedores', '/perfil']) {
    await page.goto(ruta)
    await expect(page).toHaveURL(/\/productos$/)
    await expect(page.getByText('solo para administradores')).toBeVisible()
  }
  // Ni siquiera se pidieron datos de esas secciones.
  expect(api.solicitudes.filter((s) => /compras|proveedores|inventario/.test(s.ruta))).toHaveLength(0)
})

test('credenciales incorrectas muestran el error y no cierran nada', async ({ page }) => {
  await prepararApi(page)
  await page.goto('/')
  await page.getByLabel('Correo electrónico').fill('admin@percha.test')
  await page.getByLabel('Contraseña').fill('otra-clave')
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByRole('alert')).toContainText('Correo o contraseña incorrectos')
  await expect(page).toHaveURL(/\/iniciar-sesion$/)
  await expect(page.getByLabel('Correo electrónico')).toHaveValue('admin@percha.test')
})

test('al recargar la sesión se conserva, y un token vencido vuelve al inicio con aviso', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Productos', level: 1 })).toBeVisible()

  await page.evaluate(() => sessionStorage.setItem('percha.token', 'token-vencido'))
  await page.reload()
  await expect(page).toHaveURL(/\/iniciar-sesion$/)
  await expect(page.getByText('Tu sesión venció')).toBeVisible()
})

test('al cerrar sesión a mano el siguiente usuario entra a Inicio', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Compras')
  await expect(page.getByRole('heading', { name: 'Compras', level: 1 })).toBeVisible()
  await cerrarSesion(page)
  await page.getByLabel('Correo electrónico').fill(CREDENCIALES.vendedor.correo)
  await page.getByLabel('Contraseña').fill(CREDENCIALES.vendedor.clave)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByRole('heading', { name: 'Hola, Luis', level: 1 })).toBeVisible()
  expect(new URL(page.url()).pathname).toBe('/')
  await expect(page.getByText('solo para administradores')).toHaveCount(0)
})

test('el menú no tiene opciones que aún no existen y sí incluye Ventas', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await abrirMenu(page)
  await expect(page.getByText('Más adelante')).toHaveCount(0)
  await expect(page.getByRole('navigation', { name: 'Menú principal' }).getByRole('link', { name: 'Ventas', exact: true })).toHaveCount(1)
})

test('en celular el menú es un botón: se abre, se cierra con Escape y al navegar', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'el botón de menú solo existe en pantallas angostas')
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  const boton = page.getByRole('button', { name: 'Menú', exact: true })
  const menu = page.getByRole('navigation', { name: 'Menú principal' })
  await expect(boton).toHaveAttribute('aria-expanded', 'false')
  await expect(boton).toHaveAttribute('aria-controls', 'menu-panel')
  await expect(menu.getByRole('link', { name: 'Compras' })).toBeHidden()
  await sinDesborde(page)

  await boton.click()
  await expect(boton).toHaveAttribute('aria-expanded', 'true')
  await expect(menu.getByRole('link', { name: 'Compras' })).toBeVisible()
  await expect(page.getByText(CREDENCIALES.administrador.nombre)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Cerrar sesión' })).toBeVisible()
  await sinDesborde(page)

  await page.keyboard.press('Escape')
  await expect(boton).toHaveAttribute('aria-expanded', 'false')
  await expect(boton).toBeFocused()

  await boton.click()
  await menu.getByRole('link', { name: 'Compras' }).click()
  await expect(page.getByRole('heading', { name: 'Compras', level: 1 })).toBeVisible()
  await expect(boton).toHaveAttribute('aria-expanded', 'false') // al navegar se cierra
})

test('el administrador no ve el costo en el detalle del producto, pero sí en el formulario de edición', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.getByRole('link', { name: 'Jean slim' }).click()
  await expect(page.getByRole('heading', { name: 'Jean slim', level: 1 })).toBeVisible()
  await expect(page.getByText('Precio de venta').first()).toBeVisible()
  await expect(page.getByText('Costo de compra')).toHaveCount(0)
  await expect(page.getByText('B/. 22.00')).toHaveCount(0)
  await page.getByRole('link', { name: 'Editar producto' }).click()
  await expect(page.getByLabel('Costo de compra')).toHaveValue('22.00')
})
