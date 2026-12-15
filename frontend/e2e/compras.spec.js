import { expect, test } from '@playwright/test'
import { iniciarSesion, prepararApi, sinDesborde, tablasSinCortes, irA } from './ayudas.js'

test('registrar una compra muestra el total del sistema y sube el stock', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Compras')
  await expect(page.getByRole('row', { name: /F-0091/ })).toBeVisible()
  await sinDesborde(page)
  await tablasSinCortes(page)
  await page.getByRole('link', { name: 'Nueva compra' }).click()

  await page.getByLabel('Proveedor').selectOption({ label: 'Textiles del Istmo' })
  await page.getByLabel('Número de documento').fill('F-0500')
  await page.getByLabel('Variante del artículo 1').selectOption({ label: 'Jean slim, 34 negro (JEAN-34-NEG)' })
  await expect(page.getByLabel('Costo unitario del artículo 1')).toHaveValue('22.00') // el costo del catálogo, editable
  await page.getByLabel('Cantidad del artículo 1').fill('10')
  await page.getByRole('button', { name: 'Agregar otro artículo' }).click()
  await tablasSinCortes(page)
  await page.getByLabel('Variante del artículo 2').selectOption({ label: 'Jean slim, 34 negro (JEAN-34-NEG)' })
  await page.getByLabel('Costo unitario del artículo 2').fill('21.00')
  await sinDesborde(page)

  // La misma variante dos veces: la API la rechaza y el error aparece en la pantalla.
  await page.getByRole('button', { name: 'Guardar compra' }).click()
  await expect(page.getByRole('alert')).toContainText('Los datos enviados no son válidos')
  await expect(page.getByText('Error: Una variante no puede repetirse en la misma compra.')).toBeVisible()

  await page.getByRole('button', { name: 'Quitar el artículo 2' }).click()
  await page.getByRole('button', { name: 'Guardar compra' }).click()
  await expect(page.getByRole('heading', { name: /Compra #\d+/, level: 1 })).toBeVisible()
  await expect(page.getByText('Compra guardada')).toBeVisible()
  await expect(page.getByText('B/. 220.00').first()).toBeVisible() // 10 x 22.00, calculado por la API
  expect(api.datos.variantes.find((v) => v.sku === 'JEAN-34-NEG').stock).toBe(10)
  await sinDesborde(page)
})
