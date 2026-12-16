import { expect, test } from '@playwright/test'
import { CREDENCIALES, iniciarSesion, irA, prepararApi, sinDesborde } from './ayudas.js'

async function entrar(page, rol) {
  await page.goto('/')
  await page.getByLabel('Correo electrónico').fill(CREDENCIALES[rol].correo)
  await page.getByLabel('Contraseña').fill(CREDENCIALES[rol].clave)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
}

test('el administrador entra a Inicio: cifras del día, alertas y tareas', async ({ page }) => {
  await prepararApi(page)
  await entrar(page, 'administrador')
  await expect(page.getByRole('heading', { name: 'Hola, Ana', level: 1 })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Ventas de hoy' })).toBeVisible()
  await expect(page.getByRole('heading', { name: /^Ganancia de / })).toBeVisible()
  await expect(page.getByRole('heading', { name: /alertas de stock abiertas/ })).toBeVisible()
  await expect(page.getByText('Inventario de hoy')).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await sinDesborde(page)
  await page.getByRole('navigation', { name: 'Tareas de hoy' }).getByRole('link', { name: 'Registrar compra' }).click()
  await expect(page).toHaveURL(/\/compras\/nueva$/)
})

test('el vendedor entra a Inicio, busca una prenda y no se pide nada de administración', async ({ page }) => {
  const api = await prepararApi(page)
  await entrar(page, 'vendedor')
  await expect(page.getByRole('heading', { name: 'Hola, Luis', level: 1 })).toBeVisible()
  await expect(page.getByRole('heading', { name: /Promociones vigentes/ })).toBeVisible()
  await page.getByLabel('SKU o nombre').fill('jean')
  await page.getByLabel('SKU o nombre').press('Enter')
  await expect(page.getByRole('list', { name: 'Prendas encontradas' })).toContainText('Jean slim')
  await sinDesborde(page)
  expect(api.solicitudes.filter((s) => /reportes|alertas|compras|proveedores|inventario/.test(s.ruta))).toHaveLength(0)
})

test('el logo reduce el menú a iconos, muestra los nombres al señalar y lo recuerda al recargar', async ({ page, isMobile }) => {
  test.skip(isMobile, 'en celular el menú se abre con su botón')
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  const menu = page.locator('.menu')
  const ancho = () => menu.evaluate((e) => Math.round(e.getBoundingClientRect().width))
  const completo = await ancho()
  await page.getByRole('button', { name: 'Percha, reducir menú' }).click()
  await expect.poll(ancho).toBeLessThan(90)
  const reportes = menu.getByRole('link', { name: 'Reportes' })
  await reportes.hover()
  await expect(page.locator('.globo')).toHaveText('Reportes')
  // A la altura del encabezado también queda encima de todo, no detrás.
  await menu.getByRole('link', { name: 'Productos' }).hover()
  await expect(page.locator('.globo')).toHaveText('Productos')
  const encima = await page.locator('.globo').evaluate((g) => {
    g.style.pointerEvents = 'auto'
    const r = g.getBoundingClientRect()
    return document.elementFromPoint(r.right - 4, r.top + r.height / 2) === g
  })
  expect(encima).toBe(true)
  await reportes.click()
  await expect(page.getByRole('heading', { name: 'Reportes', level: 1 })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Percha, expandir menú' })).toBeVisible()
  await expect.poll(ancho).toBeLessThan(90)
  await page.getByRole('button', { name: 'Percha, expandir menú' }).click()
  await expect.poll(ancho).toBe(completo)
})

test('en celular el logo no reduce nada, aunque en la computadora se haya dejado reducido', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'solo para pantallas angostas')
  await prepararApi(page)
  await page.addInitScript(() => localStorage.setItem('percha.menu', 'reducido'))
  await iniciarSesion(page, 'administrador')
  await expect(page.getByRole('button', { name: /^Percha,/ })).toHaveCount(0)
  await irA(page, 'Inicio')
  await expect(page.getByRole('heading', { name: 'Hola, Ana' })).toBeVisible()
  await sinDesborde(page)
})

test('en la lista, la prenda se tiñe con el color que se señala', async ({ page, isMobile }) => {
  test.skip(isMobile, 'al pasar el puntero solo en computadora')
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  const fila = page.getByRole('row', { name: /Jean slim/ })
  const cuerpo = fila.locator('.ficha svg > path:not([fill="none"])').first()
  const antes = await cuerpo.getAttribute('fill')
  await fila.getByRole('listitem').nth(1).hover()
  await expect(cuerpo).not.toHaveAttribute('fill', antes)
})

const PANTALLAS = {
  administrador: ['/', '/reportes', '/productos', '/productos/7', '/productos/7/editar', '/categorias', '/proveedores', '/compras', '/compras/nueva', '/inventario/ajustes', '/inventario/movimientos', '/ventas', '/devoluciones', '/promociones', '/alertas', '/asistente'],
  vendedor: ['/', '/ventas/nueva', '/promociones'],
}
for (const ancho of [375, 1366]) {
  test(`ninguna pantalla se sale del ancho a ${ancho} px`, async ({ page, isMobile }) => {
    test.skip(isMobile !== (ancho === 375), 'cada ancho se prueba en su tipo de equipo')
    test.slow()
    await prepararApi(page)
    await page.setViewportSize({ width: ancho, height: 768 })
    for (const [rol, rutas] of Object.entries(PANTALLAS)) {
      await page.evaluate(() => sessionStorage.clear()).catch(() => {}) // en la primera vuelta aún no hay página
      await iniciarSesion(page, rol)
      for (const ruta of rutas) {
        await page.goto(ruta)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await page.waitForLoadState('networkidle')
        await test.step(`${rol} ${ruta}`, () => sinDesborde(page))
      }
    }
  })
}
