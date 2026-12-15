import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ErrorApi } from '../api/cliente.js'
import { dinero, fechaHora, situacionStock } from '../utilidades/formato.js'
import { AvisoError } from './Aviso.jsx'
import Campo from './Campo.jsx'
import Paginacion from './Paginacion.jsx'

describe('Campo', () => {
  it('asocia etiqueta, ayuda y error con el control', () => {
    render(
      <Campo id="x" etiqueta="Nombre" requerido ayuda="Ayuda" error="Falta">
        {(p) => <input {...p} />}
      </Campo>,
    )
    const entrada = screen.getByLabelText(/Nombre/)
    expect(entrada).toHaveAttribute('aria-invalid', 'true')
    expect(entrada).toHaveAttribute('aria-required', 'true')
    expect(entrada).toHaveAccessibleDescription('Ayuda Error: Falta')
  })

  it('sin error no marca el campo como inválido', () => {
    render(<Campo id="x" etiqueta="Nombre">{(p) => <input {...p} />}</Campo>)
    expect(screen.getByLabelText('Nombre')).not.toHaveAttribute('aria-invalid')
  })
})

describe('AvisoError', () => {
  it('muestra el mensaje, el detalle de stock y los campos que el formulario no muestra', () => {
    const error = new ErrorApi({
      estado: 409,
      codigo: 'STOCK_INSUFICIENTE',
      mensaje: 'No hay stock suficiente.',
      detalle: [{ variante_id: 1, sku: 'CAM-M-AZU', solicitado: 3, disponible: 1 }],
    })
    render(<AvisoError error={error} titulo="No se pudo" />)
    expect(screen.getByRole('alert')).toHaveTextContent('No hay stock suficiente.')
    expect(screen.getByText('CAM-M-AZU: pediste 3 y hay 1.')).toBeInTheDocument()
  })

  it('no repite los campos que ya tienen su propio mensaje', () => {
    const error = new ErrorApi({ estado: 422, codigo: 'VALIDACION_FALLIDA', mensaje: 'Inválido.', detalle: [{ campo: 'a', problema: 'mal a' }, { campo: 'b', problema: 'mal b' }] })
    render(<AvisoError error={error} camposMostrados={['a']} />)
    expect(screen.queryByText(/mal a/)).not.toBeInTheDocument()
    expect(screen.getByText('b: mal b')).toBeInTheDocument()
  })

  it('sin error no dibuja nada', () => {
    const { container } = render(<AvisoError error={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('Paginacion', () => {
  const dibujar = (props, ruta = '/x') =>
    render(<MemoryRouter initialEntries={[ruta]}><Paginacion nombre="producto" plural="productos" {...props} /></MemoryRouter>)

  it('conserva los filtros en los enlaces y marca la página actual', () => {
    dibujar({ total: 57, pagina: 2, tamano: 20 }, '/x?q=jean&pagina=2')
    expect(screen.getByText('Mostrando 21 a 40 de 57 productos')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Siguiente' })).toHaveAttribute('href', '/x?q=jean&pagina=3')
    expect(screen.getByRole('link', { name: 'Anterior' })).toHaveAttribute('href', '/x?q=jean')
    expect(screen.getByRole('link', { name: 'Página 2, página actual' })).toHaveAttribute('aria-current', 'page')
  })

  it('en la última página, Siguiente no es un enlace', () => {
    dibujar({ total: 25, pagina: 2, tamano: 20 })
    expect(screen.queryByRole('link', { name: 'Siguiente' })).not.toBeInTheDocument()
  })

  it('con una sola página no muestra botones', () => {
    dibujar({ total: 3, pagina: 1, tamano: 20 })
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
    expect(screen.getByText('Mostrando 1 a 3 de 3 productos')).toBeInTheDocument()
  })
})

describe('formato', () => {
  it('el dinero queda como texto, sin convertir', () => {
    expect(dinero('45.50')).toBe('B/. 45.50')
    expect(dinero('9999999999.99')).toBe('B/. 9999999999.99')
  })
  it('la fecha se muestra en hora de Panamá, día/mes/año', () => {
    expect(fechaHora('2026-12-14T15:30:00-05:00')).toBe('14/12/2026, 3:30 p. m.')
    expect(fechaHora('2026-12-14T23:30:00-05:00')).toContain('14/12/2026')
  })
  it('la situación del stock', () => {
    expect(situacionStock({ stock: 0, stock_minimo: 2 }).texto).toBe('Agotado')
    expect(situacionStock({ stock: 3, stock_minimo: 3 }).texto).toBe('Stock bajo')
    expect(situacionStock({ stock: 4, stock_minimo: 3 }).texto).toBe('Stock suficiente')
  })
})
