import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, configurarCliente, consultarSalud, ErrorApi } from './cliente.js'

function responder(estado, cuerpo) {
  return vi.fn().mockResolvedValue({
    ok: estado >= 200 && estado < 300,
    status: estado,
    json: async () => {
      if (cuerpo === undefined) throw new SyntaxError('sin json')
      return cuerpo
    },
  })
}

describe('cliente de la API', () => {
  const alVencerSesion = vi.fn()
  beforeEach(() => {
    alVencerSesion.mockReset()
    configurarCliente({ obtenerToken: () => 'abc', alVencerSesion })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('agrega el token y quita los parámetros vacíos', async () => {
    const falso = responder(200, { items: [] })
    vi.stubGlobal('fetch', falso)
    await api.get('/productos', { parametros: { q: 'jean', activo: '', pagina: 2, categoria_id: undefined } })
    const [url, opciones] = falso.mock.calls[0]
    expect(url).toBe('/api/productos?q=jean&pagina=2')
    expect(opciones.headers.Authorization).toBe('Bearer abc')
  })

  it('envía el cuerpo como JSON y no manda token si no hay', async () => {
    configurarCliente({ obtenerToken: () => null })
    const falso = responder(201, { id: 1 })
    vi.stubGlobal('fetch', falso)
    await api.post('/categorias', { nombre: 'Jeans' })
    const [, opciones] = falso.mock.calls[0]
    expect(opciones.method).toBe('POST')
    expect(opciones.body).toBe('{"nombre":"Jeans"}')
    expect(opciones.headers['Content-Type']).toBe('application/json')
    expect(opciones.headers.Authorization).toBeUndefined()
  })

  it('interpreta el formato de error de la API', async () => {
    vi.stubGlobal('fetch', responder(409, { error: { codigo: 'SKU_DUPLICADO', mensaje: 'Ya existe ese SKU.', detalle: null } }))
    const error = await api.post('/x', {}).catch((e) => e)
    expect(error).toBeInstanceOf(ErrorApi)
    expect(error).toMatchObject({ estado: 409, codigo: 'SKU_DUPLICADO', mensaje: 'Ya existe ese SKU.' })
  })

  it('lleva los 422 al campo correspondiente', async () => {
    const detalle = [
      { campo: 'precio_venta', problema: 'No puede ser menor que el precio de costo.' },
      { campo: 'articulos.0.cantidad', problema: 'Valor fuera del rango permitido.' },
    ]
    vi.stubGlobal('fetch', responder(422, { error: { codigo: 'VALIDACION_FALLIDA', mensaje: 'Los datos enviados no son válidos.', detalle } }))
    const error = await api.post('/x', {}).catch((e) => e)
    expect(error.campos).toEqual({
      precio_venta: 'No puede ser menor que el precio de costo.',
      'articulos.0.cantidad': 'Valor fuera del rango permitido.',
    })
  })

  it('un detalle que no es una lista de campos no rompe nada', async () => {
    vi.stubGlobal('fetch', responder(404, { error: { codigo: 'NO_ENCONTRADO', mensaje: 'No existe.', detalle: { recurso: 'producto', id: 9 } } }))
    const error = await api.get('/productos/9').catch((e) => e)
    expect(error.campos).toEqual({})
    expect(error.detalle).toEqual({ recurso: 'producto', id: 9 })
  })

  it('maneja la red caída', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const error = await api.get('/productos').catch((e) => e)
    expect(error.esRed).toBe(true)
    expect(error.estado).toBe(0)
    expect(error.mensaje).toMatch(/No se pudo conectar/)
  })

  it('un error sin JSON (por ejemplo un 502 del proxy) da un mensaje comprensible', async () => {
    vi.stubGlobal('fetch', responder(502, undefined))
    const error = await api.get('/productos').catch((e) => e)
    expect(error.codigo).toBe('ERROR_INTERNO')
    expect(error.mensaje).toMatch(/servidor/)
  })

  it.each(['TOKEN_VENCIDO', 'TOKEN_INVALIDO', 'NO_AUTENTICADO'])('un 401 %s cierra la sesión', async (codigo) => {
    vi.stubGlobal('fetch', responder(401, { error: { codigo, mensaje: 'x', detalle: null } }))
    await api.get('/productos').catch(() => {})
    expect(alVencerSesion).toHaveBeenCalledTimes(1)
  })

  it('avisa con el token que usó la solicitud (para ignorar respuestas tardías de otra sesión)', async () => {
    vi.stubGlobal('fetch', responder(401, { error: { codigo: 'TOKEN_VENCIDO', mensaje: 'x', detalle: null } }))
    await api.get('/productos').catch(() => {})
    expect(alVencerSesion).toHaveBeenCalledWith(expect.any(ErrorApi), 'abc')
  })

  it('403 USUARIO_INACTIVO cierra la sesión solo si había token (no al iniciar sesión)', async () => {
    vi.stubGlobal('fetch', responder(403, { error: { codigo: 'USUARIO_INACTIVO', mensaje: 'x', detalle: null } }))
    await api.get('/productos').catch(() => {})
    expect(alVencerSesion).toHaveBeenCalledTimes(1)
    configurarCliente({ obtenerToken: () => null })
    await api.post('/auth/login', {}).catch(() => {})
    expect(alVencerSesion).toHaveBeenCalledTimes(1)
  })

  it('CREDENCIALES_INVALIDAS no cierra la sesión', async () => {
    vi.stubGlobal('fetch', responder(401, { error: { codigo: 'CREDENCIALES_INVALIDAS', mensaje: 'Mal.', detalle: null } }))
    await api.post('/auth/login', {}).catch(() => {})
    expect(alVencerSesion).not.toHaveBeenCalled()
  })

  it('un 403 no cierra la sesión', async () => {
    vi.stubGlobal('fetch', responder(403, { error: { codigo: 'PERMISO_DENEGADO', mensaje: 'No.', detalle: null } }))
    await api.get('/compras').catch(() => {})
    expect(alVencerSesion).not.toHaveBeenCalled()
  })

  describe('salud', () => {
    it('acepta ok y degradado (503) y rechaza lo demás', async () => {
      vi.stubGlobal('fetch', responder(200, { estado: 'ok' }))
      expect(await consultarSalud()).toBe('ok')
      vi.stubGlobal('fetch', responder(503, { estado: 'degradado' }))
      expect(await consultarSalud()).toBe('degradado')
      vi.stubGlobal('fetch', responder(500, { otra: 1 }))
      await expect(consultarSalud()).rejects.toThrow(/inesperada/)
    })
  })
})
