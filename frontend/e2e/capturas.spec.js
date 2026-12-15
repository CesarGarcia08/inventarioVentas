// Capturas de las pantallas de ventas, devoluciones y promociones para que César las revise.
// No es una prueba: solo corre si se define PERCHA_CAPTURAS con la carpeta de destino, por ejemplo
//   $env:PERCHA_CAPTURAS = "C:\ruta\app15"; npx playwright test e2e/capturas.spec.js
import path from 'node:path'
import { expect, test } from '@playwright/test'
import { iniciarSesion, prepararApi } from './ayudas.js'

const destino = process.env.PERCHA_CAPTURAS
test.skip(!destino, 'Define PERCHA_CAPTURAS con la carpeta de destino para guardar capturas.')
test.describe.configure({ mode: 'serial', timeout: 120000 })

let numero = 0
async function foto(page, testInfo, nombre) {
  numero += 1
  await page.evaluate(() => document.activeElement?.blur?.())
  await page.screenshot({ path: path.join(destino, `${String(numero).padStart(2, '0')}-${nombre}-${testInfo.project.name}.png`), fullPage: true })
}
const CARRITO = [
  { variante_id: 12, cantidad: '2', sku: 'CAM-M-AZU', producto: 'Camiseta básica', talla: 'M', color: 'azul', categoria: 'Camisetas' },
  { variante_id: 15, cantidad: '1', sku: 'JEAN-32-NEG', producto: 'Jean slim', talla: '32', color: 'negro', categoria: 'Jeans' },
]
const nuevaVenta = async (page, ruta = '/ventas/nueva') => {
  await page.goto(ruta)
  await expect(page.getByRole('heading', { name: 'Nueva venta', level: 1 })).toBeVisible()
}

test('capturas del vendedor y del administrador', async ({ page }, testInfo) => {
  numero = 0
  const api = await prepararApi(page)
  api.datos.variantes.push({ id: 40, sku: 'GOR-U-GRI', producto_id: 5, talla: 'Única', color: 'gris', stock: 4, stock_minimo: 1 })
  await iniciarSesion(page, 'vendedor')

  // ---- Nueva venta ----
  await nuevaVenta(page)
  await foto(page, testInfo, 'nueva-venta-vacia')
  await page.getByLabel('SKU o nombre').fill('jean')
  await expect(page.getByRole('button', { name: /Agregar Jean slim 32 negro/ })).toBeVisible()
  await foto(page, testInfo, 'nueva-venta-busqueda')
  await page.getByLabel('SKU o nombre').fill('zzz')
  await expect(page.getByText(/No hay prendas con/)).toBeVisible()
  await foto(page, testInfo, 'nueva-venta-sin-resultados')

  await page.getByLabel('SKU o nombre').fill('CAM-M-AZU')
  await page.getByLabel('SKU o nombre').press('Enter')
  await page.getByLabel('SKU o nombre').fill('CAM-M-AZU')
  await page.getByLabel('SKU o nombre').press('Enter')
  await page.getByLabel('SKU o nombre').fill('JEAN-32-NEG')
  await page.getByLabel('SKU o nombre').press('Enter')
  await expect(page.getByLabel('Totales de la venta').getByText('B/. 87.21')).toBeVisible()
  await page.getByLabel('Nota de la venta (opcional)').fill('Cliente frecuente')
  await foto(page, testInfo, 'nueva-venta-carrito')

  api.demorar('POST', /^\/ventas\/calcular$/, [3000])
  await page.getByRole('button', { name: 'Agregar una unidad de Camiseta básica M azul' }).click()
  await expect(page.getByText('Calculando totales…')).toBeVisible()
  await foto(page, testInfo, 'nueva-venta-calculando')
  await expect(page.getByLabel('Totales de la venta')).toBeVisible()
  await page.getByRole('button', { name: 'Quitar una unidad de Camiseta básica M azul' }).click()
  await expect(page.getByLabel('Totales de la venta').getByText('B/. 87.21')).toBeVisible()

  await page.getByLabel('Unidades de Jean slim 32 negro').fill('7')
  await expect(page.getByRole('alert')).toContainText('pediste 7 y solo hay 3 unidades')
  await foto(page, testInfo, 'nueva-venta-sin-stock')
  await page.getByLabel('Unidades de Jean slim 32 negro').fill('1')

  // Producto inactivo (un carrito guardado con una gorra que ya no se vende)
  await page.evaluate((lineas) => sessionStorage.setItem('percha.borrador.venta.2', JSON.stringify({ lineas, notas: '' })), [
    { variante_id: 40, cantidad: '1', sku: 'GOR-U-GRI', producto: 'Gorra de lana', talla: 'Única', color: 'gris', categoria: 'Accesorios' },
    ...CARRITO,
  ])
  await nuevaVenta(page)
  await expect(page.getByRole('alert')).toContainText('ya no está a la venta')
  await foto(page, testInfo, 'nueva-venta-producto-inactivo')
  await page.getByRole('button', { name: 'Quitar estas prendas del carrito' }).click()

  // Se corta la conexión al confirmar
  await expect(page.getByRole('button', { name: 'Confirmar venta' })).toBeEnabled()
  api.perderRespuesta('POST', /^\/ventas$/)
  await page.getByRole('button', { name: 'Confirmar venta' }).click()
  await expect(page.getByText(/Venta #102,/)).toBeVisible()
  await foto(page, testInfo, 'nueva-venta-red-incierta')
  await page.getByRole('button', { name: 'Sí aparece: vaciar el carrito' }).click()

  // Venta confirmada (comprobante)
  await page.evaluate((lineas) => sessionStorage.setItem('percha.borrador.venta.2', JSON.stringify({ lineas, notas: 'Cliente frecuente' })), CARRITO)
  await nuevaVenta(page)
  await expect(page.getByLabel('Totales de la venta').getByText('B/. 87.21')).toBeVisible()
  await page.getByRole('button', { name: 'Confirmar venta' }).click()
  await expect(page.getByText('Venta registrada')).toBeVisible()
  await foto(page, testInfo, 'venta-comprobante')

  // ---- Ventas ----
  await page.goto('/ventas')
  await expect(page.getByRole('row', { name: /#101/ })).toBeVisible()
  await foto(page, testInfo, 'ventas-lista')
  await page.getByLabel('Desde').fill('2026-12-20')
  await page.getByRole('button', { name: 'Filtrar' }).click()
  await expect(page.getByText('No hay ventas con esas fechas')).toBeVisible()
  await foto(page, testInfo, 'ventas-vacia')
  api.forzar('GET', /^\/ventas$/, api.error(500, 'ERROR_INTERNO', 'El servidor tuvo un problema. Intenta de nuevo en un momento.'))
  await page.goto('/ventas')
  await expect(page.getByRole('alert')).toBeVisible()
  await foto(page, testInfo, 'ventas-error')
  api.limpiarForzados()
  await page.goto('/ventas/101')
  await expect(page.getByRole('link', { name: '#7' })).toBeVisible()
  await foto(page, testInfo, 'venta-detalle')

  // ---- Devoluciones ----
  await page.goto('/ventas/101/devolver')
  await expect(page.getByRole('heading', { name: 'Devolución de la venta #101', level: 1 })).toBeVisible()
  await foto(page, testInfo, 'devolucion-formulario')
  await page.getByRole('button', { name: 'Registrar devolución' }).click()
  await expect(page.getByText('Error: Escribe el motivo de la devolución.')).toBeVisible()
  await foto(page, testInfo, 'devolucion-errores')
  await page.getByLabel(/Unidades a devolver de Camiseta básica M azul/).fill('1')
  await page.getByLabel(/Motivo/).fill('Defecto de costura')
  await page.getByLabel('Revisé las prendas y están en buen estado').check()
  api.forzar('POST', /^\/devoluciones$/, api.error(409, 'DEVOLUCION_EXCEDE_VENDIDO', 'La devolución supera lo vendido.', [{ detalle_venta_id: 201, vendido: 2, ya_devuelto: 2, solicitado: 1 }]), 1)
  await page.getByRole('button', { name: 'Registrar devolución' }).click()
  await expect(page.getByRole('alert')).toContainText('Solo quedan 0 por devolver')
  await foto(page, testInfo, 'devolucion-excede-vendido')
  await page.getByLabel(/Unidades a devolver de Camiseta básica M azul/).fill('1')
  await page.getByLabel(/Motivo/).fill('Defecto de costura')
  await page.getByLabel('Revisé las prendas y están en buen estado').check()
  api.perderRespuesta('POST', /^\/devoluciones$/)
  await page.getByRole('button', { name: 'Registrar devolución' }).click()
  await expect(page.getByText(/Devolución #8,/)).toBeVisible()
  await foto(page, testInfo, 'devolucion-red-incierta')
  await page.goto('/ventas/102/devolver')
  await page.getByLabel(/Unidades a devolver de Camiseta básica M azul/).fill('1')
  await page.getByLabel(/Unidades a devolver de Jean slim 32 negro/).fill('1')
  await page.getByLabel(/Motivo/).fill('Cambio de talla')
  await page.getByLabel('Revisé las prendas y están en buen estado').check()
  await page.getByRole('button', { name: 'Registrar devolución' }).click()
  await expect(page.getByText('Devolución registrada')).toBeVisible()
  await foto(page, testInfo, 'devolucion-registrada')
  await page.goto('/devoluciones')
  await expect(page.getByRole('row', { name: /#7/ })).toBeVisible()
  await foto(page, testInfo, 'devoluciones-lista')
  await page.getByLabel('Venta n.º').fill('100')
  await page.getByRole('button', { name: 'Filtrar' }).click()
  await expect(page.getByText('La venta #100 no tiene devoluciones')).toBeVisible()
  await foto(page, testInfo, 'devoluciones-vacia')

  // ---- Promociones del vendedor ----
  await page.goto('/promociones')
  await expect(page.getByRole('row', { name: /Camisetas 10 %/ })).toBeVisible()
  await foto(page, testInfo, 'promociones-vendedor')
  api.datos.promociones.find((p) => p.id === 4).activa = false
  await page.goto('/promociones')
  await expect(page.getByText('Hoy no hay promociones vigentes')).toBeVisible()
  await foto(page, testInfo, 'promociones-vendedor-vacio')
  api.datos.promociones.find((p) => p.id === 4).activa = true

  // ---- Sesión vencida con carrito ----
  await page.evaluate((lineas) => sessionStorage.setItem('percha.borrador.venta.2', JSON.stringify({ lineas, notas: '' })), CARRITO)
  await nuevaVenta(page)
  await expect(page.getByLabel('Totales de la venta').getByText('B/. 87.21')).toBeVisible()
  api.forzar('POST', /^\/ventas$/, api.error(401, 'TOKEN_VENCIDO', 'La sesión venció.'), 1)
  await page.getByRole('button', { name: 'Confirmar venta' }).click()
  await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible()
  await foto(page, testInfo, 'sesion-vencida')
  await page.getByLabel('Correo electrónico').fill('vendedor@percha.test')
  await page.getByLabel('Contraseña').fill('clave-falsa-2')
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByText('Tu carrito sigue aquí')).toBeVisible()
  await expect(page.getByLabel('Totales de la venta').getByText('B/. 87.21')).toBeVisible()
  await foto(page, testInfo, 'carrito-recuperado')
})

test('capturas de promociones del administrador', async ({ page }, testInfo) => {
  numero = 30
  const api = await prepararApi(page)
  await iniciarSesion(page, 'administrador')
  await page.goto('/promociones')
  await expect(page.getByRole('row', { name: /Camisetas 10 %/ })).toBeVisible()
  await foto(page, testInfo, 'promociones-admin')
  await page.getByRole('button', { name: 'Desactivar Camisetas 10 %' }).click()
  await expect(page.getByText('Promoción «Camisetas 10 %» desactivada.')).toBeVisible()
  await foto(page, testInfo, 'promociones-admin-desactivada')
  await page.goto('/promociones/nueva')
  await expect(page.getByRole('heading', { name: 'Nueva promoción', level: 1 })).toBeVisible()
  await foto(page, testInfo, 'promocion-nueva')
  await page.getByRole('button', { name: 'Crear promoción' }).click()
  await expect(page.getByText('Error: Escribe el nombre de la promoción.')).toBeVisible()
  await foto(page, testInfo, 'promocion-errores')
  await page.getByLabel(/Nombre/).fill('Jeans de enero')
  await page.getByLabel(/Descuento/).fill('12.5')
  await page.getByLabel(/Primer día/).fill('2027-01-10')
  await page.getByLabel(/Último día/).fill('2027-01-05')
  await page.getByLabel('Aplica a').selectOption({ label: 'Jeans' })
  await page.getByRole('button', { name: 'Crear promoción' }).click()
  await expect(page.getByText('Error: No puede ser anterior a la fecha de inicio.')).toBeVisible()
  await foto(page, testInfo, 'promocion-error-api')
  await page.goto('/promociones/5/editar')
  await expect(page.getByRole('heading', { name: 'Editar promoción', level: 1 })).toBeVisible()
  await foto(page, testInfo, 'promocion-editar')
  api.datos.promociones.length = 0
  await page.goto('/promociones')
  await expect(page.getByText('Todavía no hay promociones')).toBeVisible()
  await foto(page, testInfo, 'promociones-admin-vacio')
})
