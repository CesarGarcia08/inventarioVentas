import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { api as cliente } from '../api/cliente.js'
import { instalarFetchFalso } from '../pruebas/fetchFalso.js'
import { ProveedorSesion, useSesion } from './SesionContext.jsx'

let pedidoLento = null
function Sonda() {
  const lenta = () => {
    pedidoLento = cliente.get('/productos').catch(() => {})
  }
  const { estado, usuario, aviso, esAdministrador, iniciarSesion, cerrarSesion } = useSesion()
  return (
    <div>
      <p data-testid="estado">{estado}</p>
      <p data-testid="usuario">{usuario ? `${usuario.nombre}/${usuario.rol}/${esAdministrador}` : '-'}</p>
      <p data-testid="aviso">{aviso ?? '-'}</p>
      <button onClick={() => iniciarSesion('admin@percha.test', 'clave-falsa-1')}>entrar</button>
      <button onClick={() => iniciarSesion('admin@percha.test', 'mal').catch(() => {})}>entrar mal</button>
      <button onClick={() => iniciarSesion('vendedor@percha.test', 'clave-falsa-2')}>entrar vendedor</button>
      <button onClick={cerrarSesion}>salir</button>
      <button onClick={lenta}>pedir</button>
    </div>
  )
}

const dibujar = () => render(<ProveedorSesion><Sonda /></ProveedorSesion>)

describe('sesión', () => {
  beforeEach(() => {
    sessionStorage.clear()
    instalarFetchFalso(crearApiFalsa())
  })

  it('empieza anónima sin token', () => {
    dibujar()
    expect(screen.getByTestId('estado')).toHaveTextContent('anonima')
  })

  it('al iniciar sesión guarda el token en sessionStorage y no en localStorage', async () => {
    dibujar()
    await userEvent.click(screen.getByRole('button', { name: 'entrar' }))
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('activa'))
    expect(screen.getByTestId('usuario')).toHaveTextContent('Ana Pérez/administrador/true')
    expect(sessionStorage.getItem('percha.token')).toBe('token-admin')
    expect(localStorage.getItem('percha.token')).toBeNull()
  })

  it('con credenciales incorrectas sigue anónima y no muestra aviso de sesión vencida', async () => {
    dibujar()
    await userEvent.click(screen.getByText('entrar mal'))
    await waitFor(() => expect(fetch).toHaveBeenCalled())
    expect(screen.getByTestId('estado')).toHaveTextContent('anonima')
    expect(screen.getByTestId('aviso')).toHaveTextContent('-')
  })

  it('al recargar valida el token guardado con /api/auth/yo', async () => {
    sessionStorage.setItem('percha.token', 'token-vendedor')
    dibujar()
    expect(screen.getByTestId('estado')).toHaveTextContent('verificando')
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('activa'))
    expect(screen.getByTestId('usuario')).toHaveTextContent('Luis Mora/vendedor/false')
    expect(fetch.mock.calls[0][0]).toBe('/api/auth/yo')
  })

  it('un token vencido cierra la sesión, lo borra y avisa', async () => {
    sessionStorage.setItem('percha.token', 'token-vencido')
    dibujar()
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('anonima'))
    expect(screen.getByTestId('aviso')).toHaveTextContent(/venció/)
    expect(sessionStorage.getItem('percha.token')).toBeNull()
  })

  it('cerrar sesión borra el token', async () => {
    dibujar()
    await userEvent.click(screen.getByRole('button', { name: 'entrar' }))
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('activa'))
    await userEvent.click(screen.getByText('salir'))
    expect(screen.getByTestId('estado')).toHaveTextContent('anonima')
    expect(sessionStorage.getItem('percha.token')).toBeNull()
  })

  it('un 401 tardío de un token viejo no cierra la sesión nueva', async () => {
    const api = crearApiFalsa()
    const { fetch: falso } = instalarFetchFalso(api)
    dibujar()
    await userEvent.click(screen.getByRole('button', { name: 'entrar' }))
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('activa'))
    // Una solicitud con el token viejo queda en espera...
    const original = falso.getMockImplementation()
    let responderTarde
    falso.mockImplementation((url, op) =>
      url.startsWith('/api/productos')
        ? new Promise((r) => { responderTarde = () => r({ ok: false, status: 401, json: async () => ({ error: { codigo: 'TOKEN_VENCIDO', mensaje: 'x', detalle: null } }) }) })
        : original(url, op),
    )
    await userEvent.click(screen.getByText('pedir'))
    // ...se cierra la sesión y se entra con otra...
    await userEvent.click(screen.getByText('salir'))
    falso.mockImplementation(original)
    await userEvent.click(screen.getByText('entrar vendedor'))
    await waitFor(() => expect(screen.getByTestId('usuario')).toHaveTextContent('Luis Mora'))
    // ...y recién entonces llega el 401 del token viejo.
    await act(async () => {
      responderTarde()
      await pedidoLento // el 401 ya llegó y el cliente ya lo procesó (dentro de act: si cerrara la sesión, se vería)
    })
    expect(screen.getByTestId('estado')).toHaveTextContent('activa')
    expect(sessionStorage.getItem('percha.token')).toBe('token-vendedor')
  })
})
