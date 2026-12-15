// Una función por ruta de la API (specs/api.md). Sin lógica de negocio.
import { api } from './cliente.js'

export const autenticacion = {
  iniciarSesion: (email, password) => api.post('/auth/login', { email, password }),
  quienSoy: (opciones) => api.get('/auth/yo', opciones),
}

export const categorias = {
  listar: () => api.get('/categorias'),
  crear: (nombre) => api.post('/categorias', { nombre }),
  renombrar: (id, nombre) => api.patch(`/categorias/${id}`, { nombre }),
}

export const productos = {
  listar: (parametros) => api.get('/productos', { parametros }),
  obtener: (id) => api.get(`/productos/${id}`),
  crear: (datos) => api.post('/productos', datos),
  cambiar: (id, datos) => api.patch(`/productos/${id}`, datos),
  crearVariante: (id, datos) => api.post(`/productos/${id}/variantes`, datos),
}

export const variantes = {
  listar: (parametros) => api.get('/variantes', { parametros }),
  obtener: (id) => api.get(`/variantes/${id}`),
  cambiar: (id, datos) => api.patch(`/variantes/${id}`, datos),
}

export const proveedores = {
  listar: (parametros) => api.get('/proveedores', { parametros }),
  crear: (datos) => api.post('/proveedores', datos),
  cambiar: (id, datos) => api.patch(`/proveedores/${id}`, datos),
}

export const compras = {
  listar: (parametros) => api.get('/compras', { parametros }),
  obtener: (id) => api.get(`/compras/${id}`),
  crear: (datos) => api.post('/compras', datos),
}

export const inventario = {
  movimientos: (parametros) => api.get('/inventario/movimientos', { parametros }),
  ajustar: (datos) => api.post('/inventario/ajustes', datos),
}
