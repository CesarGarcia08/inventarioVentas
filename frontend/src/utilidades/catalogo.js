import { useMemo } from 'react'
import { variantes } from '../api/servicios.js'
import { cargarTodas, useCargar } from './hooks.js'

// Ordena lo que dicen las variantes: los colores y la categoría de cada producto, y el stock actual de cada variante.
// Un mismo color escrito distinto («Negro», «negro») cuenta una vez.
export function agruparVariantes(items) {
  const productos = new Map()
  const porId = new Map()
  for (const v of items) {
    porId.set(v.id, v)
    if (!productos.has(v.producto.id)) productos.set(v.producto.id, { categoria: v.categoria.nombre, colores: [] })
    const { colores } = productos.get(v.producto.id)
    if (!colores.some((c) => c.toLowerCase() === v.color.toLowerCase())) colores.push(v.color)
  }
  return { productos, variantes: porId }
}

// Una sola consulta (paginada si hay más de 100). Es un adorno: si falla, las pantallas siguen con el azul mezclilla.
export function useCatalogo() {
  const { datos, cargando, error } = useCargar(() => cargarTodas(variantes.listar), 'catalogo')
  const agrupado = useMemo(() => agruparVariantes(datos?.items ?? []), [datos])
  return { ...agrupado, cargando, error }
}
