import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { crearApiFalsa } from '../../e2e/apiFalsa.js'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const pedidas = (api) => api.solicitudes.filter((s) => s.ruta === '/alertas-stock')
const filaDe = (sku) => screen.getByRole('row', { name: new RegExp(sku) })

describe('Alertas de stock', () => {
  it('por defecto lista las abiertas, con sus datos y el stock al emitir', async () => {
    const api = crearApiFalsa()
    renderizarApp('/alertas', { api })
    expect(await screen.findByRole('heading', { name: 'Alertas de stock', level: 1 })).toBeInTheDocument()
    await screen.findByText('JEAN-34-NEG')
    expect(pedidas(api)[0].consulta).toEqual({ estado: 'abiertas', pagina: '1', tamano: '20' })
    const encabezados = screen.getAllByRole('columnheader').map((c) => c.textContent)
    expect(encabezados).toEqual(['Producto', 'SKU', 'Talla', 'Color', 'Stock al emitir', 'Stock mínimo', 'Emitida', 'Estado de la alerta', 'Envío del aviso'])
    const fila = filaDe('JEAN-34-NEG')
    expect(fila).toHaveTextContent('Jean slim')
    expect(fila).toHaveTextContent('negro')
    expect(fila).toHaveTextContent('14/12/2026')
    expect(fila).toHaveTextContent('Abierta')
    expect(screen.getByRole('link', { name: 'Abiertas' })).toHaveAttribute('aria-current', 'true')
    expect(screen.getByText(/no el de ahora/)).toBeInTheDocument()
  })

  it('muestra los tres estados de envío con texto: enviada, fallida con su error y pendiente', async () => {
    const api = crearApiFalsa()
    api.datos.alertas.push({ id: 25, variante_id: 11, stock_al_emitir: 3, stock_minimo: 3, emitida_en: '2026-12-14T16:00:00-05:00', estado_envio: 'pendiente', error_envio: null, repuesta_en: null })
    renderizarApp('/alertas', { api })
    await screen.findByText('CAM-L-AZU')
    expect(filaDe('JEAN-34-NEG')).toHaveTextContent('Enviada a n8n')
    expect(screen.getByText(/n8n aceptó el aviso; no garantiza que el correo haya llegado/)).toBeInTheDocument()
    expect(filaDe('JEAN-32-NEG')).toHaveTextContent('Envío fallido')
    expect(filaDe('JEAN-32-NEG')).toHaveTextContent('n8n no responde')
    expect(filaDe('CAM-L-AZU')).toHaveTextContent('Envío pendiente')
    // El texto nunca promete que el correo llegó.
    expect(document.body.textContent).not.toMatch(/correo (fue )?(entregado|recibido)|llegó al correo/i)
  })

  it('no ofrece reintentar el envío (la API no lo tiene)', async () => {
    renderizarApp('/alertas')
    await screen.findByText('JEAN-32-NEG')
    expect(screen.queryByRole('button', { name: /reenviar|reintentar|enviar de nuevo/i })).not.toBeInTheDocument()
    expect(screen.getByText(/no se reenvían desde aquí/)).toBeInTheDocument()
  })

  it('"Todas" muestra también las repuestas con su fecha y pagina de a 20', async () => {
    const api = crearApiFalsa()
    const { usuario } = renderizarApp('/alertas', { api })
    await screen.findByText('JEAN-32-NEG')
    await usuario.click(screen.getByRole('link', { name: 'Todas' }))
    await screen.findByText(/Mostrando 1 a 20 de 23 alertas/)
    expect(pedidas(api).at(-1).consulta).toEqual({ estado: 'todas', pagina: '1', tamano: '20' })
    const repuesta = screen.getAllByRole('row').find((f) => f.textContent.includes('Repuesta'))
    expect(repuesta).toHaveTextContent(/\d{2}\/11\/2026/)
    await usuario.click(screen.getByRole('link', { name: 'Siguiente' }))
    await screen.findByText(/Mostrando 21 a 23 de 23 alertas/)
    expect(pedidas(api).at(-1).consulta).toEqual({ estado: 'todas', pagina: '2', tamano: '20' })
    expect(screen.getAllByRole('row')).toHaveLength(4)
  })

  it('el filtro y la página vienen de la URL', async () => {
    const api = crearApiFalsa()
    renderizarApp('/alertas?estado=todas&pagina=2', { api })
    await screen.findByText(/Mostrando 21 a 23 de 23 alertas/)
    expect(screen.getByRole('link', { name: 'Todas' })).toHaveAttribute('aria-current', 'true')
  })

  it('sin alertas abiertas explica qué pasa y ofrece ver las cerradas', async () => {
    const api = crearApiFalsa()
    api.datos.alertas.length = 0
    renderizarApp('/alertas', { api })
    expect(await screen.findByText('No hay alertas abiertas')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver también las cerradas' })).toHaveAttribute('href', '/alertas?estado=todas')
  })

  it('un error de carga se reintenta', async () => {
    const api = crearApiFalsa()
    api.forzar('GET', /^\/alertas-stock$/, api.error(500, 'ERROR_INTERNO', 'Falló.'), 1)
    const { usuario } = renderizarApp('/alertas', { api })
    const alerta = await screen.findByRole('alert')
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('JEAN-34-NEG')).toBeInTheDocument()
  })

  it('un estado de envío desconocido se muestra como texto sin romper', async () => {
    const api = crearApiFalsa()
    api.datos.alertas.find((a) => a.id === 24).estado_envio = 'rara'
    renderizarApp('/alertas', { api })
    expect(await screen.findByText('Envío: rara')).toBeInTheDocument()
  })
})
