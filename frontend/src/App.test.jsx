import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App.jsx'

function simularRespuesta(estadoHttp, cuerpo) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: estadoHttp >= 200 && estadoHttp < 300,
      status: estadoHttp,
      json: async () => cuerpo,
    }),
  )
}

describe('App', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('muestra el nombre y el estado de carga', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Percha' })).toBeInTheDocument()
    expect(screen.getByText(/Consultando/)).toBeInTheDocument()
  })

  it('muestra que todo funciona cuando la API responde ok', async () => {
    simularRespuesta(200, { estado: 'ok', base_de_datos: 'disponible' })
    render(<App />)
    expect(await screen.findByText(/El sistema funciona/)).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/salud', expect.anything())
  })

  it('avisa que la base de datos no está disponible', async () => {
    simularRespuesta(503, { estado: 'degradado', base_de_datos: 'no_disponible' })
    render(<App />)
    expect(await screen.findByText(/base de datos no está disponible/)).toBeInTheDocument()
  })

  it('muestra un error si la API no responde', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)
    expect(await screen.findByText(/No se pudo consultar la API/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })
})
