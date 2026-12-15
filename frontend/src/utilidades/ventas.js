// Interpreta los errores de venta y devolución de la API en frases con el nombre de la prenda.
// No calcula nada: solo cuenta las unidades (enteros) y arma textos con lo que dice `error.detalle`.

export const nombrePrenda = (l) => `${l.producto} ${l.talla} ${l.color}`.replace(/\s+/g, ' ').trim()

const lista = (error) => (Array.isArray(error?.detalle) ? error.detalle.filter((d) => d && typeof d === 'object') : [])

// `lineas`: las del carrito ({variante_id, sku, producto, talla, color}). Devuelve:
//  - titulo y mensaje para el aviso,
//  - frases: una por prenda afectada,
//  - porVariante: { variante_id: frase corta } para marcar la línea del carrito,
//  - quitables: variantes que hay que sacar del carrito (producto inactivo o que ya no existe).
export function interpretarErrorVenta(error, lineas) {
  const buscar = (id) => lineas.find((l) => l.variante_id === id)
  const nombre = (d) => {
    const l = buscar(d.variante_id)
    if (l) return `${nombrePrenda(l)} (${l.sku})`
    return d.producto ? `${d.producto} (${d.sku})` : (d.sku ?? 'Una prenda')
  }
  const resultado = { titulo: 'No se pudo registrar la venta', mensaje: error.mensaje, frases: [], porVariante: {}, quitables: [] }

  if (error.codigo === 'STOCK_INSUFICIENTE') {
    resultado.titulo = 'Falta stock para esta venta'
    resultado.mensaje = 'Baja la cantidad o quita estas prendas del carrito para poder confirmar.'
    for (const d of lista(error)) {
      const hay = d.disponible === 0 ? 'ya no hay unidades' : `solo ${d.disponible === 1 ? 'hay 1 unidad' : `hay ${d.disponible} unidades`}`
      resultado.frases.push(`${nombre(d)}: pediste ${d.solicitado} y ${hay}.`)
      resultado.porVariante[d.variante_id] = d.disponible === 0 ? 'No quedan unidades.' : `Solo hay ${d.disponible}.`
    }
  } else if (error.codigo === 'PRODUCTO_INACTIVO') {
    resultado.titulo = 'Hay prendas que ya no se venden'
    resultado.mensaje = 'Quita estas prendas del carrito para poder confirmar.'
    for (const d of lista(error)) {
      resultado.frases.push(`${nombre(d)} ya no está a la venta.`)
      resultado.porVariante[d.variante_id] = 'Ya no está a la venta.'
      resultado.quitables.push(d.variante_id)
    }
  } else if (error.estado === 404 && error.detalle?.recurso === 'variante') {
    const id = error.detalle.id
    const l = buscar(id)
    resultado.titulo = 'Una prenda del carrito ya no existe'
    resultado.mensaje = 'Quítala del carrito para poder confirmar.'
    resultado.frases.push(`${l ? `${nombrePrenda(l)} (${l.sku})` : `La variante n.º ${id}`} ya no existe.`)
    resultado.porVariante[id] = 'Ya no existe.'
    resultado.quitables.push(id)
  } else {
    for (const d of lista(error)) if (d.campo) resultado.frases.push(`${d.campo}: ${d.problema}`)
  }
  return resultado
}

// DEVOLUCION_EXCEDE_VENDIDO: una frase por artículo; `lineas` son las de la venta ({id, sku, producto, talla, color}).
export function interpretarExcesoDevolucion(error, lineas) {
  return lista(error).map((d) => {
    const l = lineas.find((x) => x.id === d.detalle_venta_id)
    const queda = Math.max(0, d.vendido - d.ya_devuelto)
    return `${l ? `${nombrePrenda(l)} (${l.sku})` : `Artículo n.º ${d.detalle_venta_id}`}: se vendieron ${d.vendido}, ya se devolvieron ${d.ya_devuelto} y pediste devolver ${d.solicitado}. Solo quedan ${queda} por devolver.`
  })
}
