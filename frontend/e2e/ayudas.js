import { expect } from '@playwright/test'
import { crearApiFalsa, instalarApiFalsa } from './apiFalsa.js'

export const CREDENCIALES = {
  administrador: { correo: 'admin@percha.test', clave: 'clave-falsa-1', nombre: 'Ana Pérez' },
  vendedor: { correo: 'vendedor@percha.test', clave: 'clave-falsa-2', nombre: 'Luis Mora' },
}

// Prepara una API falsa para la página y la devuelve (para mirar qué se envió o forzar errores).
export async function prepararApi(page, opciones) {
  const api = crearApiFalsa()
  await instalarApiFalsa(page, api, opciones)
  return api
}

// Entra directo a Productos, que es donde empiezan casi todas las pruebas; la entrada normal a Inicio se prueba en pantalla-inicio.spec.js.
export async function iniciarSesion(page, rol, destino = '/productos') {
  const { correo, clave } = CREDENCIALES[rol]
  await page.goto(destino)
  await page.getByLabel('Correo electrónico').fill(correo)
  await page.getByLabel('Contraseña').fill(clave)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByRole('heading', { name: 'Productos', level: 1 })).toBeVisible()
}

// El contenido nunca debe ser más ancho que la pantalla. `.principal` recorta lo que se sale sin ensanchar el documento,
// así que además se mide cada elemento, salvo lo que está dentro de una zona que se desplaza o recorta a propósito.
export async function sinDesborde(page) {
  const salidos = await page.evaluate(() => {
    const contenida = (e) => {
      for (let p = e.parentElement; p && !p.matches('.principal, body'); p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return true
      return false
    }
    const anchos = [...document.querySelectorAll('.contenido *:not(svg *)')]
      .filter((e) => e.getBoundingClientRect().width > 1 && e.getBoundingClientRect().right > window.innerWidth + 1 && !contenida(e))
      .map((e) => `${e.tagName}.${e.className}`)
    const documento = document.documentElement.scrollWidth - window.innerWidth
    return documento > 0 ? [`documento: ${documento} px`, ...anchos] : anchos
  })
  expect(salidos).toEqual([])
}

// Ninguna tabla debe quedar cortada: sin desplazamiento horizontal dentro de su contenedor.
export async function tablasSinCortes(page) {
  const cortadas = await page.evaluate(() =>
    [...document.querySelectorAll('.tabla-wrap')]
      .filter((e) => e.scrollWidth > e.clientWidth + 1)
      .map((e) => e.getAttribute('aria-label')),
  )
  expect(cortadas).toEqual([])
}

// En celular el menú está cerrado detrás del botón "Menú"; en computadora siempre está a la vista.
export async function abrirMenu(page) {
  const boton = page.getByRole('button', { name: 'Menú', exact: true })
  if ((await boton.isVisible()) && (await boton.getAttribute('aria-expanded')) !== 'true') await boton.click()
}

export async function irA(page, enlace) {
  await abrirMenu(page)
  await page.getByRole('navigation', { name: 'Menú principal' }).getByRole('link', { name: enlace }).click()
}

export async function cerrarSesion(page) {
  await abrirMenu(page)
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
}
