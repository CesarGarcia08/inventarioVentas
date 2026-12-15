// Conecta la API falsa de e2e/apiFalsa.js a `fetch` para las pruebas de Vitest.
import { vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'

export function instalarFetchFalso(api = crearApiFalsa()) {
  const falso = vi.fn(async (url, opciones = {}) => {
    const destino = new URL(url, 'http://localhost')
    const token = (opciones.headers?.Authorization ?? '').replace(/^Bearer /, '') || null
    const resultado = api.responder({
      metodo: opciones.method ?? 'GET',
      ruta: destino.pathname.replace(/^\/api/, ''),
      consulta: Object.fromEntries(destino.searchParams.entries()),
      cuerpo: opciones.body ? JSON.parse(opciones.body) : undefined,
      token,
    })
    if (resultado.demoraMs) await new Promise((r) => setTimeout(r, resultado.demoraMs))
    if (resultado === 'caida') throw new TypeError('Failed to fetch')
    return { ok: resultado.estado >= 200 && resultado.estado < 300, status: resultado.estado, json: async () => resultado.cuerpo }
  })
  vi.stubGlobal('fetch', falso)
  return { api, fetch: falso }
}
