import { expect, test } from '@playwright/test'

test('la página de inicio confirma que la API y la base responden', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Percha' })).toBeVisible()
  await expect(page.getByRole('status')).toContainText('El sistema funciona')
})

test('avisa si la base de datos no está disponible y permite reintentar', async ({ page }) => {
  // Se simula la caída: la respuesta 503 es la misma que da el backend sin PostgreSQL.
  await page.route('**/api/salud', (ruta) =>
    ruta.fulfill({ status: 503, json: { estado: 'degradado', base_de_datos: 'no_disponible' } }),
  )
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('la base de datos no está disponible')

  await page.unroute('**/api/salud')
  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(page.getByRole('status')).toContainText('El sistema funciona')
})
