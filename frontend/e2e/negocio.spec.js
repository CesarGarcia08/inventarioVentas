import { expect, test } from '@playwright/test'
import { crearApiFalsa } from './apiFalsa.js'
import { irA, iniciarSesion, prepararApi, sinDesborde, tablasSinCortes } from './ayudas.js'

const RANGO = '/reportes?desde=2026-12-08&hasta=2026-12-15'
// Los totales esperados salen de la misma API falsa (que suma las ventas y devoluciones de las otras pantallas).
const esperado = crearApiFalsa().responder({ metodo: 'GET', ruta: '/reportes/ventas-por-dia', consulta: { desde: '2026-12-08', hasta: '2026-12-15' }, token: 'token-admin' }).cuerpo

test('reportes: totales de la API, gráfico con neto negativo, tabla y cambio por talla', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Reportes')
  await expect(page.getByRole('heading', { name: 'Reportes', level: 1 })).toBeVisible()
  await page.goto(RANGO)
  const totales = page.getByLabel('Totales del período')
  await expect(totales).toContainText(`B/. ${esperado.totales.ventas_total}`)
  await expect(totales).toContainText(`B/. ${esperado.totales.devoluciones_total}`)
  await expect(totales).toContainText(`B/. ${esperado.totales.neto}`)
  await expect(page.locator('.grafico-barra.negativa')).toHaveCount(2) // el 9 y el 15 de diciembre
  await expect(page.locator('.grafico-cero')).toBeVisible()
  await page.getByText('Ver datos en tabla').first().click()
  await expect(page.getByRole('row', { name: /09\/12\/2026/ })).toContainText('B/. -21.40')
  await expect(page.getByRole('list', { name: 'Unidades netas por producto' })).toBeVisible()
  await page.getByRole('link', { name: 'Por talla' }).click()
  await expect(page.getByRole('list', { name: 'Unidades netas por talla' })).toBeVisible()
  await expect(page).toHaveURL(/agrupar=talla/)
  await expect(page.getByLabel('Cifras del inventario')).toContainText('B/. 1179.00')
  await sinDesborde(page)
  await tablasSinCortes(page)
})

test('reportes: 366 días y 1 día caben sin desbordar, y 367 da el error en su campo', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.goto('/reportes?desde=2026-01-01&hasta=2027-01-01')
  await expect(page.locator('.grafico-dia')).toHaveCount(366)
  await sinDesborde(page)
  await page.goto('/reportes?desde=2026-12-14&hasta=2026-12-14')
  await expect(page.locator('.grafico-dia')).toHaveCount(1)
  await sinDesborde(page)
  await page.goto('/reportes?desde=2026-01-01&hasta=2027-01-02')
  await expect(page.getByText('Error: El rango no puede pasar de 366 días.')).toBeVisible()
  await expect(page.getByLabel('Hasta')).toHaveAttribute('aria-invalid', 'true')
})

test('reportes: por defecto va del día 1 del mes a hoy en Panamá', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.goto('/reportes')
  const hoy = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Panama' }).format(new Date())
  await expect(page.getByLabel('Hasta')).toHaveValue(hoy)
  await expect(page.getByLabel('Desde')).toHaveValue(`${hoy.slice(0, 8)}01`)
  await page.getByRole('link', { name: 'Hoy' }).click()
  await expect(page).toHaveURL(new RegExp(`desde=${hoy}&hasta=${hoy}`))
  await expect(page.getByLabel('Desde')).toHaveValue(hoy)
})

test('reportes: un bloque que falla se reintenta sin tocar los otros', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  api.forzar('GET', /^\/reportes\/mas-vendidos$/, api.error(500, 'ERROR_INTERNO', 'Falló.'))
  await page.goto(RANGO)
  await expect(page.getByRole('alert')).toContainText('No se pudo cargar la información')
  await expect(page.getByLabel('Totales del período')).toBeVisible()
  api.limpiarForzados()
  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(page.getByRole('list', { name: 'Unidades netas por producto' })).toBeVisible()
})

test('alertas: abiertas por defecto, estados de envío con texto y todas con páginas', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Alertas de stock')
  await expect(page.getByRole('heading', { name: 'Alertas de stock', level: 1 })).toBeVisible()
  const fallida = page.getByRole('row', { name: /JEAN-32-NEG/ })
  await expect(fallida).toContainText('Envío fallido')
  await expect(fallida).toContainText('n8n no responde')
  await expect(page.getByRole('row', { name: /JEAN-34-NEG/ })).toContainText('Enviada a n8n')
  await expect(page.getByRole('columnheader', { name: 'Stock al emitir' })).toBeVisible()
  await expect(page.getByRole('button', { name: /reenviar|reintentar/i })).toHaveCount(0)
  await sinDesborde(page)
  await tablasSinCortes(page)
  await page.getByRole('link', { name: 'Todas' }).click()
  await expect(page.getByText('Mostrando 1 a 20 de 23 alertas')).toBeVisible()
  await page.getByRole('link', { name: 'Siguiente' }).click()
  await expect(page.getByText('Mostrando 21 a 23 de 23 alertas')).toBeVisible()
  await expect(page).toHaveURL(/estado=todas&pagina=2/)
  await sinDesborde(page)
})

test('asistente: espera con segundos, respuesta con los datos reales y errores sin perder la pregunta', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await irA(page, 'Asistente de IA')
  await expect(page.getByRole('heading', { name: 'Asistente de IA', level: 1 })).toBeVisible()
  const campo = page.getByLabel(/Tu pregunta/)

  // 503 primero: la pregunta se queda y Reintentar funciona.
  api.forzar('POST', /^\/asistente\/consultas$/, api.error(503, 'ASISTENTE_NO_DISPONIBLE', 'El asistente no está disponible en este momento.'), 1)
  api.demorar('POST', /^\/asistente\/consultas$/, [0, 2500])
  await campo.fill('¿Qué tallas de jeans se vendieron más este mes?')
  await campo.press('Enter')
  await expect(page.getByRole('alert')).toContainText('El asistente no está disponible')
  await expect(campo).toHaveValue('¿Qué tallas de jeans se vendieron más este mes?')
  await sinDesborde(page)

  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(page.getByText('Consultando al asistente…')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Consultando…' })).toBeDisabled()
  await expect(page.locator('.segundos')).toContainText(/Van [1-9]\d* s\./)
  await expect(page.getByText(/Puede tardar cerca de 2 minutos/).first()).toBeVisible()
  await sinDesborde(page)

  await expect(page.getByRole('heading', { name: 'Datos reales de la base' })).toBeVisible()
  const respuesta = page.getByRole('article')
  await expect(respuesta.getByRole('heading', { name: 'Más vendidos', level: 4 })).toBeVisible()
  await expect(respuesta.getByRole('row', { name: /32/ }).first()).toContainText('6')
  await expect(respuesta).toContainText('Categoría: Jeans')
  await expect(page.getByText('el sistema escribió las cifras con los datos de la base')).toBeVisible()
  await expect(campo).toHaveValue('')
  await sinDesborde(page)
  await tablasSinCortes(page)

  // Una segunda pregunta: valor del inventario, con la más reciente primero.
  await campo.fill('¿Cuánto vale el inventario actual?')
  await campo.press('Enter')
  await expect(page.getByRole('article')).toHaveCount(2)
  await expect(page.getByRole('article').first().getByLabel('Cifras del inventario')).toContainText('B/. 558.00')
})

test('el vendedor no ve el grupo Negocio y la URL lo devuelve a Productos', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'vendedor')
  const abrirMenu = page.getByRole('button', { name: 'Menú' })
  if (await abrirMenu.isVisible()) await abrirMenu.click()
  const menu = page.getByRole('navigation', { name: 'Menú principal' })
  for (const nombre of ['Reportes', 'Alertas de stock', 'Asistente de IA']) await expect(menu.getByRole('link', { name: nombre })).toHaveCount(0)
  for (const ruta of ['/reportes', '/alertas', '/asistente']) {
    await page.goto(ruta)
    await expect(page.getByText(/solo para administradores/)).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Productos', level: 1 })).toBeVisible()
  }
  expect(api.solicitudes.filter((s) => /reportes|alertas|asistente/.test(s.ruta))).toEqual([])
})

test('reportes: la ganancia usa lo que manda la API, lista y tabla coinciden y una pérdida se distingue sin color', async ({ page }) => {
  await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  const esperadoGanancia = (desde, hasta) => crearApiFalsa().responder({ metodo: 'GET', ruta: '/reportes/ganancia', consulta: { desde, hasta, limite: '10' }, token: 'token-admin' }).cuerpo
  const real = esperadoGanancia('2026-12-08', '2026-12-15')
  await page.goto(RANGO)
  const cifras = page.getByLabel('Cifras de la ganancia')
  await expect(cifras).toContainText(`B/. ${real.totales.ingresos}`)
  await expect(cifras).toContainText(`B/. ${real.totales.costo}`)
  await expect(cifras).toContainText(`B/. ${real.totales.ganancia}`)
  await expect(page.getByText('Se muestran hasta 10, de mayor a menor ganancia.')).toBeVisible()
  await expect(page.getByRole('list', { name: 'Ganancia por producto' }).getByRole('listitem')).toHaveCount(real.productos.length)
  await page.locator('section[aria-labelledby="r-ganancia"] details summary').click()
  const tabla = page.getByRole('region', { name: 'Ganancia por producto, en tabla' })
  await expect(tabla.getByRole('row')).toHaveCount(real.productos.length + 1)
  await expect(tabla.getByRole('row', { name: new RegExp(real.productos[0].producto) })).toContainText(`B/. ${real.productos[0].ganancia}`)
  await sinDesborde(page)
  await tablasSinCortes(page)

  // El 9/12 solo hay una devolución: la pérdida lleva rayas y la palabra «Pérdida».
  await page.goto('/reportes?desde=2026-12-09&hasta=2026-12-09')
  await expect(page.getByText('Pérdida: se devolvió más de lo que se ganó')).toBeVisible()
  await expect(page.getByRole('list', { name: 'Ganancia por producto' }).getByText('Pérdida', { exact: true })).toBeVisible()
  await expect(page.locator('.barras-h-barra.negativa')).toHaveCount(1)
  await sinDesborde(page)
})

test('reportes: el vendedor no entra a la ganancia y la API le da 403', async ({ page }) => {
  const api = await prepararApi(page)
  await iniciarSesion(page, 'vendedor')
  await page.goto(RANGO)
  await expect(page.getByRole('heading', { name: 'Ganancia', level: 2 })).toHaveCount(0)
  expect(api.solicitudes.filter((s) => s.ruta === '/reportes/ganancia')).toEqual([])
  expect(api.responder({ metodo: 'GET', ruta: '/reportes/ganancia', consulta: { desde: '2026-12-01', hasta: '2026-12-02' }, token: 'token-vendedor' }).estado).toBe(403)
})
