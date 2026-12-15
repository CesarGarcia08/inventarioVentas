import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import App from '../App.jsx'
import { renderizarApp } from '../pruebas/ayudas.jsx'

afterEach(() => vi.unstubAllGlobals())

describe('inicio de sesión', () => {
  it('sin sesión lleva al inicio de sesión y no muestra avisos si todo responde', async () => {
    renderizarApp('/productos', { rol: null })
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('el administrador entra a Productos y ve su nombre y rol', async () => {
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null })
    await usuario.type(await screen.findByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Productos', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Ana Pérez')).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.token')).toBe('token-admin')
  })

  it('credenciales incorrectas muestran el mensaje de la API y siguen en el formulario', async () => {
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null })
    await usuario.type(await screen.findByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'incorrecta')
    await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Correo o contraseña incorrectos.')
    expect(screen.getByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(screen.queryByText(/Tu sesión se cerró/)).not.toBeInTheDocument()
  })

  it('pide los campos vacíos sin llamar a la API', async () => {
    const { usuario, fetch } = renderizarApp('/iniciar-sesion', { rol: null })
    await usuario.click(await screen.findByRole('button', { name: 'Iniciar sesión' }))
    expect(screen.getByText('Error: Escribe tu correo electrónico.')).toBeInTheDocument()
    expect(screen.getByLabelText('Correo electrónico')).toHaveAttribute('aria-invalid', 'true')
    expect(fetch.mock.calls.some(([url]) => url === '/api/auth/login')).toBe(false)
  })

  it('no permite enviar dos veces mientras espera la respuesta', async () => {
    const { usuario, fetch } = renderizarApp('/iniciar-sesion', { rol: null })
    const original = fetch.getMockImplementation()
    let liberar
    fetch.mockImplementation((url, op) =>
      url === '/api/auth/login' ? new Promise((r) => { liberar = () => r(original(url, op)) }) : original(url, op),
    )
    await usuario.type(await screen.findByLabelText('Correo electrónico'), 'admin@percha.test')
    await usuario.type(screen.getByLabelText('Contraseña'), 'clave-falsa-1')
    const boton = screen.getByRole('button', { name: 'Iniciar sesión' })
    await usuario.click(boton)
    await usuario.click(screen.getByRole('button', { name: 'Entrando…' }))
    expect(fetch.mock.calls.filter(([url]) => url === '/api/auth/login')).toHaveLength(1)
    liberar()
    expect(await screen.findByRole('heading', { name: 'Productos', level: 1 })).toBeInTheDocument()
  })

  it('un token vencido al recargar vuelve al inicio con el aviso y borra el token', async () => {
    renderizarApp('/productos', { rol: null })
    await screen.findByRole('heading', { name: 'Iniciar sesión' })
    cleanup()
    sessionStorage.setItem('percha.token', 'token-vencido')
    render(
      <MemoryRouter initialEntries={['/productos']}>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByText(/Tu sesión venció/)).toBeInTheDocument()
    expect(sessionStorage.getItem('percha.token')).toBeNull()
  })

  it('avisa si la API responde pero la base de datos no, y permite reintentar', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/salud$/, { estado: 503, cuerpo: { estado: 'degradado', base_de_datos: 'no_disponible' } }, 1)
    const { usuario } = renderizarApp('/iniciar-sesion', { rol: null, api })
    expect(await screen.findByRole('alert')).toHaveTextContent('la base de datos no está disponible')
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }))
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })

  it('avisa si la API no responde', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const api = crearApiFalsa()
    api.forzar('GET', /^\/salud$/, 'caida')
    renderizarApp('/iniciar-sesion', { rol: null, api })
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo consultar la API')
  })
})
