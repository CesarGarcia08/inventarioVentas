import { expect, test } from '@playwright/test'
import { prepararApi } from './ayudas.js'

test('sin sesión se ve el inicio de sesión y no avisa de nada si la API responde', async ({ page }) => {
  await prepararApi(page)
  await page.goto('/')
  await expect(page).toHaveURL(/\/iniciar-sesion$/)
  await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('avisa si la base de datos no está disponible y permite reintentar', async ({ page }) => {
  const api = await prepararApi(page)
  // Se simula la caída: la respuesta 503 es la misma que da el backend sin PostgreSQL.
  api.forzar('GET', /^\/salud$/, { estado: 503, cuerpo: { estado: 'degradado', base_de_datos: 'no_disponible' } })
  await page.goto('/iniciar-sesion')
  await expect(page.getByRole('alert')).toContainText('la base de datos no está disponible')

  api.limpiarForzados()
  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('avisa si la API no responde', async ({ page }) => {
  const api = await prepararApi(page)
  api.forzar('GET', /^\/salud$/, 'caida')
  await page.goto('/iniciar-sesion')
  await expect(page.getByRole('alert')).toContainText('No se pudo consultar la API')
})
