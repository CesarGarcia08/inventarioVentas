import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderizarApp } from '../pruebas/ayudas.jsx'

const enviados = (api, metodo) => api.solicitudes.filter((s) => s.metodo === metodo)

describe('Vendedores', () => {
  it('lista, filtra y desactiva sin salir de la pantalla', async () => {
    const { usuario, api } = renderizarApp('/vendedores')
    expect(await screen.findByRole('row', { name: /Luis Mora/ })).toBeInTheDocument()
    expect(within(screen.getByRole('row', { name: /Rosa Vega/ })).getByText('Inactivo')).toBeInTheDocument()
    await usuario.click(screen.getByRole('button', { name: 'Desactivar a Luis Mora' }))
    expect(await screen.findByText(/Luis Mora ya no puede entrar/)).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Reactivar a Luis Mora' })).toBeInTheDocument()
    expect(enviados(api, 'PATCH')[0].cuerpo).toEqual({ activo: false })
    await usuario.selectOptions(screen.getByLabelText('Estado'), 'Solo activos')
    expect(await screen.findByText('No hay vendedores con ese estado')).toBeInTheDocument()
    expect(screen.queryByText(/ya no puede entrar/)).not.toBeInTheDocument() // el aviso no queda viejo
  })

  it('crea un vendedor; primero avisa lo que falta', async () => {
    const { usuario, api } = renderizarApp('/vendedores/nuevo')
    await usuario.click(await screen.findByRole('button', { name: 'Crear vendedor' }))
    expect(screen.getByText('Error: Escribe el nombre.')).toBeInTheDocument()
    expect(screen.getByText(/Error: Escribe un correo válido/)).toBeInTheDocument()
    expect(screen.getByText('Error: Usa al menos 8 caracteres.')).toBeInTheDocument()
    await usuario.type(screen.getByLabelText(/^Nombre/), 'Iván Ríos')
    await usuario.type(screen.getByLabelText(/^Correo/), 'ivan@percha.test')
    await usuario.type(screen.getByLabelText(/^Contraseña/), 'clave-nueva')
    await usuario.type(screen.getByLabelText(/^Repite/), 'otra')
    await usuario.click(screen.getByRole('button', { name: 'Crear vendedor' }))
    expect(screen.getByText('Error: Las contraseñas no coinciden.')).toBeInTheDocument()
    expect(enviados(api, 'POST')).toHaveLength(0)
    await usuario.clear(screen.getByLabelText(/^Repite/))
    await usuario.type(screen.getByLabelText(/^Repite/), 'clave-nueva')
    await usuario.click(screen.getByRole('button', { name: 'Crear vendedor' }))
    expect(await screen.findByText(/Iván Ríos ya puede entrar/)).toBeInTheDocument()
    expect(enviados(api, 'POST')[0].cuerpo).toEqual({ nombre: 'Iván Ríos', email: 'ivan@percha.test', password: 'clave-nueva' })
  })

  it('un correo repetido se marca en su campo', async () => {
    const { usuario } = renderizarApp('/vendedores/nuevo')
    await usuario.type(await screen.findByLabelText(/^Nombre/), 'Otro')
    await usuario.type(screen.getByLabelText(/^Correo/), 'rosa@percha.test')
    await usuario.type(screen.getByLabelText(/^Contraseña/), 'clave-nueva')
    await usuario.type(screen.getByLabelText(/^Repite/), 'clave-nueva')
    await usuario.click(screen.getByRole('button', { name: 'Crear vendedor' }))
    expect(await screen.findByText('Error: Ya existe un usuario con ese correo.')).toBeInTheDocument()
  })

  it('editar sin tocar la contraseña no la envía', async () => {
    const { usuario, api } = renderizarApp('/vendedores/2/editar')
    const nombre = await screen.findByLabelText(/^Nombre/)
    await usuario.clear(nombre)
    await usuario.type(nombre, 'Luis Mora Paz')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios de Luis Mora Paz guardados.')).toBeInTheDocument()
    expect(enviados(api, 'PATCH')[0].cuerpo).toEqual({ nombre: 'Luis Mora Paz', email: 'vendedor@percha.test', activo: true })
  })

  it('eliminar pide confirmación y funciona si no hay historial', async () => {
    const { usuario, api } = renderizarApp('/vendedores/3/editar')
    await usuario.click(await screen.findByRole('button', { name: 'Eliminar' }))
    await usuario.click(screen.getByRole('button', { name: 'No eliminar' }))
    expect(screen.getByRole('button', { name: 'Eliminar' })).toHaveFocus()
    expect(enviados(api, 'DELETE')).toHaveLength(0)
    await usuario.click(screen.getByRole('button', { name: 'Eliminar' }))
    await usuario.click(screen.getByRole('button', { name: 'Sí, eliminar a Rosa Vega' }))
    expect(await screen.findByText('Se eliminó a Rosa Vega.')).toBeInTheDocument()
    await screen.findByRole('row', { name: /Luis Mora/ })
    expect(screen.queryByRole('row', { name: /Rosa Vega/ })).not.toBeInTheDocument()
  })

  it('con historial no se elimina y explica qué hacer', async () => {
    const { usuario } = renderizarApp('/vendedores/2/editar')
    await usuario.click(await screen.findByRole('button', { name: 'Eliminar' }))
    await usuario.click(screen.getByRole('button', { name: 'Sí, eliminar a Luis Mora' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Desactívalo.')
  })
})

describe('Mi perfil', () => {
  it('cambia el nombre sin pedir contraseña y el menú lo muestra', async () => {
    const { usuario, api } = renderizarApp('/perfil')
    const nombre = await screen.findByLabelText(/^Nombre/)
    expect(screen.queryByLabelText(/Contraseña actual/)).not.toBeInTheDocument()
    await usuario.clear(nombre)
    await usuario.type(nombre, 'César García')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    expect(document.querySelector('.sesion-menu strong')).toHaveTextContent('César García')
    expect(enviados(api, 'PATCH')[0].cuerpo).toEqual({ nombre: 'César García' })
  })

  it('cambiar la contraseña pide la actual y marca el campo si no es correcta', async () => {
    const { usuario, api } = renderizarApp('/perfil')
    await usuario.type(await screen.findByLabelText(/^Contraseña nueva/), 'clave-nueva')
    await usuario.type(screen.getByLabelText(/^Repite/), 'clave-nueva')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(screen.getByText('Error: Escribe tu contraseña actual.')).toBeInTheDocument()
    expect(enviados(api, 'PATCH')).toHaveLength(0)
    await usuario.type(screen.getByLabelText(/^Contraseña actual/), 'equivocada')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Error: La contraseña actual no es correcta.')).toBeInTheDocument()
    await usuario.clear(screen.getByLabelText(/^Contraseña actual/))
    await usuario.type(screen.getByLabelText(/^Contraseña actual/), 'clave-falsa-1')
    await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText(/^Contraseña nueva/)).toHaveValue(''))
  })
})
