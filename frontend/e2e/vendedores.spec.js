import { expect, test } from '@playwright/test'
import { iniciarSesion, irA, prepararApi, sinDesborde, tablasSinCortes } from './ayudas.js'

test('el administrador crea un vendedor, lo elimina y cambia su propio nombre', async ({ page }, info) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Vendedores')
  await expect(page.getByRole('heading', { name: 'Vendedores', level: 1 })).toBeVisible()
  await expect(page.getByText('rosa@percha.test')).toBeVisible()
  await sinDesborde(page)
  await tablasSinCortes(page)
  if (process.env.CAPTURAS_48) await page.screenshot({ path: `${process.env.CAPTURAS_48}/lista-${info.project.name}.png` })

  await page.getByRole('link', { name: 'Nuevo vendedor' }).click()
  await page.getByLabel('Nombre').fill('Iván Ríos')
  await page.getByLabel('Correo').fill('ivan@percha.test')
  await page.getByLabel('Contraseña', { exact: false }).first().fill('clave-nueva')
  await page.getByLabel('Repite la contraseña').fill('clave-nueva')
  await page.getByRole('button', { name: 'Crear vendedor' }).click()
  await expect(page.getByText('Iván Ríos ya puede entrar')).toBeVisible()

  await page.getByRole('link', { name: 'Editar a Iván Ríos' }).click()
  await page.getByRole('button', { name: 'Eliminar' }).click()
  await sinDesborde(page)
  if (process.env.CAPTURAS_48) await page.screenshot({ path: `${process.env.CAPTURAS_48}/editar-${info.project.name}.png`, fullPage: true })
  await page.getByRole('button', { name: 'Sí, eliminar a Iván Ríos' }).click()
  await expect(page.getByText('Se eliminó a Iván Ríos.')).toBeVisible()

  await irA(page, 'Mi perfil')
  await page.getByLabel('Nombre').fill('César García')
  await page.getByRole('button', { name: 'Guardar cambios' }).click()
  await expect(page.getByText('Cambios guardados.')).toBeVisible()
  await expect(page.locator('.sesion-menu strong')).toHaveText('César García')
  await sinDesborde(page)
  if (process.env.CAPTURAS_48) await page.screenshot({ path: `${process.env.CAPTURAS_48}/perfil-${info.project.name}.png` })
})
