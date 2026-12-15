import { expect, test } from '@playwright/test'
import { iniciarSesion, prepararApi, sinDesborde, irA } from './ayudas.js'

test('crear un producto (con un error de precio) y agregarle una variante', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.getByRole('link', { name: 'Nuevo producto' }).click()

  await page.getByLabel('Nombre del producto').fill('Jean recto')
  await page.getByLabel('Categoría').selectOption({ label: 'Jeans' })
  await expect(page.getByLabel('Costo de compra')).toHaveAccessibleDescription('Costo por unidad. Si pagaste B/. 264.00 por 12, escribe 22.00.')
  await page.getByLabel('Costo de compra').fill('30.00')
  await page.getByLabel('Precio de venta').fill('28.00')
  await page.getByRole('button', { name: 'Guardar producto' }).click()
  await expect(page.getByRole('alert')).toContainText('Los datos enviados no son válidos')
  await expect(page.getByLabel('Precio de venta')).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByText('Error: No puede ser menor que el precio de costo.')).toBeVisible()
  await expect(page.getByLabel('Nombre del producto')).toHaveValue('Jean recto') // lo escrito se conserva
  await sinDesborde(page)

  await page.getByLabel('Precio de venta').fill('48.00')
  await page.getByRole('button', { name: 'Guardar producto' }).click()
  await expect(page.getByRole('heading', { name: 'Jean recto', level: 1 })).toBeVisible()
  await expect(page.getByText('Producto guardado.')).toBeVisible()
  expect(api.datos.productos.at(-1)).toMatchObject({ nombre: 'Jean recto', precio_venta: '48.00', precio_costo: '30.00' })

  await page.getByRole('link', { name: 'Agregar variante' }).click()
  await page.getByLabel(/SKU/).fill('jean-32-neg') // ya existe
  await page.getByLabel('Talla').fill('32')
  await page.getByLabel('Color').fill('negro')
  await page.getByRole('button', { name: 'Guardar variante' }).click()
  await expect(page.getByRole('alert')).toContainText('Ya existe una variante con ese SKU')
  await expect(page.getByLabel(/SKU/)).toHaveAttribute('aria-invalid', 'true')

  await page.getByLabel(/SKU/).fill('jrec-32-neg')
  await page.getByLabel('Stock inicial (opcional)').fill('5')
  await page.getByRole('button', { name: 'Guardar variante' }).click()
  const fila = page.getByRole('row', { name: /JREC-32-NEG/ })
  await expect(fila).toBeVisible()
  await expect(fila.getByRole('cell').nth(2)).toHaveText('5')
  await sinDesborde(page)
})

test('buscar sin resultados muestra el estado vacío y se pueden quitar los filtros', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.getByLabel('Buscar por nombre').fill('chaleco')
  await page.getByRole('button', { name: 'Buscar', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'No hay productos que coincidan con «chaleco»' })).toBeVisible()
  await page.getByRole('main').getByRole('button', { name: 'Quitar filtros' }).last().click()
  await expect(page.getByRole('link', { name: 'Jean slim' })).toBeVisible()
})

test('categorías: error por nombre repetido y renombrar', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Categorías')
  await page.getByLabel('Nombre de la nueva categoría').fill('jeans')
  await page.getByRole('button', { name: 'Agregar categoría' }).click()
  await expect(page.getByRole('alert')).toContainText('Ya existe una categoría con ese nombre')
  await page.getByLabel('Nombre de la nueva categoría').fill('Pantalones')
  await page.getByRole('button', { name: 'Agregar categoría' }).click()
  await expect(page.getByRole('row', { name: /Pantalones/ })).toBeVisible()
  await page.getByRole('button', { name: 'Renombrar Pantalones' }).click()
  await page.getByLabel('Nuevo nombre de Pantalones').fill('Pantalones largos')
  await page.getByRole('button', { name: 'Guardar', exact: true }).click()
  await expect(page.getByRole('row', { name: /Pantalones largos/ })).toBeVisible()
})

test('cuando la API no responde se avisa y se puede reintentar', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  api.forzar('GET', /^\/compras$/, 'caida')
  await irA(page, 'Compras')
  await expect(page.getByRole('alert')).toContainText('No se pudo conectar con el servidor')
  api.limpiarForzados()
  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(page.getByRole('row', { name: /F-0091/ })).toBeVisible()
})
