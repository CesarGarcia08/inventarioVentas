import { expect, test } from '@playwright/test'
import { iniciarSesion, prepararApi, sinDesborde, tablasSinCortes, irA } from './ayudas.js'

test('ajustes: errores de la API en pantalla y un ajuste que sí se guarda', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Ajustar inventario')
  const variante = page.locator('#a-var')
  await variante.selectOption({ label: 'Jean slim, 32 negro (JEAN-32-NEG)' })
  await expect(page.getByText('Stock actual de JEAN-32-NEG:')).toContainText('3 unidades')

  // Conteo igual al stock: 422 SIN_DIFERENCIA, ligado al campo.
  await page.getByLabel('Conteo físico').check()
  await page.getByLabel('Stock contado en la tienda').fill('3')
  await page.getByLabel('Motivo').fill('Conteo físico de diciembre')
  await page.getByRole('button', { name: 'Guardar ajuste' }).click()
  await expect(page.getByRole('alert')).toContainText('El conteo coincide con el stock del sistema.')
  await expect(page.getByLabel('Stock contado en la tienda')).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByText('Error: El conteo coincide con el stock del sistema.')).toBeVisible()
  await sinDesborde(page)

  // Sacar más de lo que hay: 409 STOCK_INSUFICIENTE con el detalle.
  await page.getByLabel('Prenda dañada').check()
  await page.getByLabel('Cantidad que sale del inventario').fill('5')
  await page.getByRole('button', { name: 'Guardar ajuste' }).click()
  await expect(page.getByRole('alert')).toContainText('No hay stock suficiente')
  await expect(page.getByRole('alert')).toContainText('JEAN-32-NEG: pediste 5 y hay 3.')

  await page.getByLabel('Cantidad que sale del inventario').fill('1')
  await page.getByLabel('Motivo').fill('Mancha de tinta')
  await page.getByRole('button', { name: 'Guardar ajuste' }).click()
  await expect(page.getByRole('heading', { name: 'Movimientos de inventario' })).toBeVisible()
  await expect(page.getByText('Ajuste guardado. El stock de JEAN-32-NEG ahora es 2.')).toBeVisible()
  await expect(page.getByRole('row', { name: /14\/12\/2026.*Mancha de tinta/ })).toContainText('Ajuste por daño')
  await sinDesborde(page)
})

test('movimientos: filtro por tipo y página sin resultados', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Movimientos')
  await expect(page.getByRole('row', { name: /Venta #92/ })).toBeVisible()
  await page.getByLabel('Tipo de movimiento').selectOption('entrada_compra')
  await page.getByRole('button', { name: 'Filtrar' }).click()
  await expect(page.getByRole('heading', { name: 'No hay movimientos con esos filtros' })).toBeVisible()
})

test('proveedores: crear y desactivar', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Proveedores')
  await page.getByRole('link', { name: 'Nuevo proveedor' }).click()
  await page.getByRole('button', { name: 'Guardar proveedor' }).click()
  await expect(page.getByText('Error: Escribe el nombre del proveedor.')).toBeVisible()
  await page.getByLabel('Nombre del proveedor').fill('Telas del Sur')
  await page.getByRole('button', { name: 'Guardar proveedor' }).click()
  await expect(page.getByRole('row', { name: /Telas del Sur/ })).toBeVisible()
  await page.getByRole('link', { name: 'Editar a Telas del Sur' }).click()
  await page.getByLabel('Estado').selectOption('false')
  await page.getByRole('button', { name: 'Guardar cambios' }).click()
  await expect(page.getByRole('row', { name: /Telas del Sur/ })).toContainText('Inactivo')
  await sinDesborde(page)
})

test('movimientos: la tabla cabe completa y el nombre del usuario filtra por esa persona', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Movimientos')
  await expect(page.getByRole('row', { name: /Venta #92/ })).toBeVisible()
  await tablasSinCortes(page)
  await sinDesborde(page)
  await expect(page.getByLabel(/usuario/i)).toHaveCount(0)

  await page.getByRole('button', { name: 'Ver solo los movimientos de Luis Mora' }).first().click()
  await expect(page).toHaveURL(/usuario_id=2/)
  await expect(page.getByText('Solo movimientos de Luis Mora.')).toBeVisible()
  await expect(page.getByRole('row', { name: /Inventario inicial/ })).toHaveCount(0)
  await page.getByRole('button', { name: 'Quitar este filtro' }).click()
  await expect(page.getByRole('row', { name: /Inventario inicial/ })).toBeVisible()
})
