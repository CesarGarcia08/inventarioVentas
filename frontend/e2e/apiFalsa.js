// API falsa de Percha para las pruebas: responde como lo hace specs/api.md (mismos códigos, campos y errores)
// con datos en memoria. Así ninguna prueba toca la base real. Se usa de dos maneras:
//  - Playwright: `await instalarApiFalsa(page, api)` intercepta /api con page.route.
//  - Vitest: src/pruebas/fetchFalso.js la conecta a `fetch`.

export const USUARIOS = {
  'admin@percha.test': { id: 1, nombre: 'Ana Pérez', email: 'admin@percha.test', rol: 'administrador', password: 'clave-falsa-1' },
  'vendedor@percha.test': { id: 2, nombre: 'Luis Mora', email: 'vendedor@percha.test', rol: 'vendedor', password: 'clave-falsa-2' },
}
export const TOKENS = { 'token-admin': 'admin@percha.test', 'token-vendedor': 'vendedor@percha.test' }

const PANAMA = '-05:00'
const ISO = (dia, hora = '09:10:00') => `${dia}T${hora}${PANAMA}`

function error(estado, codigo, mensaje, detalle = null) {
  return { estado, cuerpo: { error: { codigo, mensaje, detalle } } }
}
const noEncontrado = (recurso, id) => error(404, 'NO_ENCONTRADO', 'El recurso no existe.', { recurso, id })
const invalido = (campo, problema) => error(422, 'VALIDACION_FALLIDA', 'Los datos enviados no son válidos.', [{ campo, problema }])
const centavos = (texto) => Math.round(Number(texto) * 100)
const aTexto = (c) => (c / 100).toFixed(2)
const DINERO = /^[0-9]{1,10}(\.[0-9]{1,2})?$/

function paginar(items, consulta) {
  const tamano = Number(consulta.tamano ?? 20)
  const pagina = Number(consulta.pagina ?? 1)
  return { items: items.slice((pagina - 1) * tamano, pagina * tamano), total: items.length, pagina, tamano }
}

export function crearApiFalsa() {
  const categorias = ['Accesorios', 'Blusas', 'Camisetas', 'Chaquetas', 'Faldas', 'Jeans', 'Vestidos'].map((nombre, i) => ({ id: i + 1, nombre }))
  const cat = (nombre) => categorias.find((c) => c.nombre === nombre)
  const productos = [
    ['Blusa de lino', 'Blusas', '32.00', '14.50', true],
    ['Camiseta básica', 'Camisetas', '20.00', '9.00', true],
    ['Chaqueta de mezclilla', 'Chaquetas', '62.00', '31.00', true],
    ['Cinturón de cuero', 'Accesorios', '18.00', '7.50', true],
    ['Gorra de lana', 'Accesorios', '12.00', '5.00', false],
    ['Falda plisada', 'Faldas', '29.90', '13.00', true],
    ['Jean slim', 'Jeans', '45.50', '22.00', true],
    ['Vestido floral', 'Vestidos', '38.00', '17.50', true],
  ].map(([nombre, categoria, venta, costo, activo], i) => ({
    id: i + 1, nombre, descripcion: nombre === 'Jean slim' ? 'Jean de corte ajustado con un poco de elástico.' : null,
    categoria_id: cat(categoria).id, precio_venta: venta, precio_costo: costo, activo,
  }))
  const idProducto = (nombre) => productos.find((p) => p.nombre === nombre).id
  const variantes = [
    ['CAM-L-AZU', 'Camiseta básica', 'L', 'azul', 12, 3],
    ['CAM-M-AZU', 'Camiseta básica', 'M', 'azul', 6, 3],
    ['JEAN-30-NEG', 'Jean slim', '30', 'negro', 9, 3],
    ['JEAN-32-AZU', 'Jean slim', '32', 'azul', 6, 3],
    ['JEAN-32-NEG', 'Jean slim', '32', 'negro', 3, 3],
    ['JEAN-34-NEG', 'Jean slim', '34', 'negro', 0, 2],
  ].map(([sku, producto, talla, color, stock, stock_minimo], i) => ({
    id: i + 11, sku, producto_id: idProducto(producto), talla, color, stock, stock_minimo,
  }))
  const proveedores = [
    ['Accesorios Bocas', null, '6455-0932', null, true],
    ['Confecciones Pacífico', 'Rodrigo Barría', '6677-1204', 'pedidos@confpacifico.example', true],
    ['Distribuidora Colón Moda', 'Elena Tuñón', '6120-8845', null, false],
    ['Textiles del Istmo', 'Marisol Quintero', '6234-5501', 'ventas@textilesistmo.example', true],
  ].map(([nombre, contacto, telefono, email, activo], i) => ({ id: i + 1, nombre, contacto, telefono, email, activo }))
  const ana = { id: 1, nombre: 'Ana Pérez' }
  const luis = { id: 2, nombre: 'Luis Mora' }
  const compras = [
    { id: 11, proveedor_id: 2, usuario: ana, fecha: ISO('2026-12-03'), numero_documento: 'F-0420', notas: null, articulos: [{ variante_id: 15, cantidad: 12, costo_unitario: '23.00' }] },
    { id: 12, proveedor_id: 4, usuario: ana, fecha: ISO('2026-12-12'), numero_documento: 'F-0091', notas: null, articulos: [{ variante_id: 12, cantidad: 12, costo_unitario: '9.00' }, { variante_id: 13, cantidad: 6, costo_unitario: '22.00' }] },
  ]
  const movimientos = [
    { id: 1, fecha: ISO('2026-12-01', '08:30:00'), variante_id: 15, tipo: 'inventario_inicial', cantidad: 8, stock_resultante: 8, motivo: 'Inventario inicial', usuario: ana, venta_id: null, compra_id: null, devolucion_id: null },
    { id: 2, fecha: ISO('2026-12-04', '11:05:00'), variante_id: 15, tipo: 'venta', cantidad: -2, stock_resultante: 6, motivo: 'Venta #92', usuario: luis, venta_id: 92, compra_id: null, devolucion_id: null },
    { id: 3, fecha: ISO('2026-12-11', '10:15:00'), variante_id: 15, tipo: 'ajuste_dano', cantidad: -3, stock_resultante: 3, motivo: 'Mancha de tinta en la bastilla', usuario: ana, venta_id: null, compra_id: null, devolucion_id: null },
  ]
  const contadores = { producto: 20, variante: 30, categoria: 20, proveedor: 20, compra: 20, movimiento: 20 }
  const registro = []
  const forzados = [] // { metodo, patron, respuesta, veces }

  const esAdmin = (u) => u.rol === 'administrador'
  const cuerpoCategoria = (c) => ({ id: c.id, nombre: c.nombre })
  const salidaProducto = (p, admin) => {
    const base = { id: p.id, nombre: p.nombre, descripcion: p.descripcion, categoria: cuerpoCategoria(categorias.find((c) => c.id === p.categoria_id)), precio_venta: p.precio_venta, activo: p.activo }
    return admin ? { ...base, precio_costo: p.precio_costo } : base
  }
  const salidaVariante = (v, admin) => {
    const p = productos.find((x) => x.id === v.producto_id)
    const base = {
      id: v.id, sku: v.sku, producto: { id: p.id, nombre: p.nombre, activo: p.activo },
      categoria: cuerpoCategoria(categorias.find((c) => c.id === p.categoria_id)),
      talla: v.talla, color: v.color, stock: v.stock, stock_minimo: v.stock_minimo, precio_venta: p.precio_venta,
    }
    return admin ? { ...base, precio_costo: p.precio_costo } : base
  }
  const salidaCompra = (c, conArticulos) => {
    const total = c.articulos.reduce((suma, a) => suma + a.cantidad * centavos(a.costo_unitario), 0)
    const resumen = {
      id: c.id, proveedor: { id: c.proveedor_id, nombre: proveedores.find((p) => p.id === c.proveedor_id).nombre },
      usuario: c.usuario, fecha: c.fecha, numero_documento: c.numero_documento, notas: c.notas, total: aTexto(total),
    }
    if (!conArticulos) return resumen
    return { ...resumen, articulos: c.articulos.map((a) => ({ ...a, sku: variantes.find((v) => v.id === a.variante_id).sku })) }
  }
  const salidaMovimiento = (m) => ({ ...m, sku: variantes.find((v) => v.id === m.variante_id).sku })
  const soloAdmin = (u) => (esAdmin(u) ? null : error(403, 'PERMISO_DENEGADO', 'Tu rol no puede usar esta ruta.'))

  function validarTexto(valor, campo, maximo, obligatorio = true) {
    if (typeof valor !== 'string') return invalido(campo, 'Debe ser un texto.')
    const t = valor.trim()
    if (obligatorio && !t) return invalido(campo, 'Texto demasiado corto.')
    if (t.length > maximo) return invalido(campo, 'Texto demasiado largo.')
    return null
  }
  function validarPrecios(cuerpo, actual = {}) {
    for (const campo of ['precio_costo', 'precio_venta']) {
      if (campo in cuerpo && !DINERO.test(String(cuerpo[campo]).trim())) return invalido(campo, 'Use un monto positivo con hasta 2 decimales, por ejemplo 45.50.')
    }
    const costo = cuerpo.precio_costo ?? actual.precio_costo
    const venta = cuerpo.precio_venta ?? actual.precio_venta
    if (centavos(venta) < centavos(costo)) return invalido('precio_venta', 'No puede ser menor que el precio de costo.')
    return null
  }
  function movimiento(variante, tipo, cantidad, motivo, usuario, origen = {}) {
    variante.stock += cantidad
    const m = { id: (contadores.movimiento += 1), fecha: ISO('2026-12-14', '15:30:00'), variante_id: variante.id, tipo, cantidad, stock_resultante: variante.stock, motivo, usuario: { id: usuario.id, nombre: usuario.nombre }, venta_id: null, compra_id: null, devolucion_id: null, ...origen }
    movimientos.push(m)
    return m
  }

  // Rutas: [método, patrón, manejador({consulta, cuerpo, usuario, params})]
  const rutas = [
    ['GET', /^\/salud$/, () => ({ estado: 200, cuerpo: { estado: 'ok', base_de_datos: 'disponible' } }), { publica: true }],
    ['POST', /^\/auth\/login$/, ({ cuerpo }) => {
      const u = USUARIOS[String(cuerpo.email ?? '').trim().toLowerCase()]
      if (!u || u.password !== cuerpo.password) return error(401, 'CREDENCIALES_INVALIDAS', 'Correo o contraseña incorrectos.')
      const { password, ...publico } = u // eslint-disable-line no-unused-vars
      return { estado: 200, cuerpo: { access_token: u.rol === 'administrador' ? 'token-admin' : 'token-vendedor', token_type: 'bearer', expira_en: 3600, usuario: publico } }
    }, { publica: true }],
    ['GET', /^\/auth\/yo$/, ({ usuario }) => ({ estado: 200, cuerpo: usuario })],

    ['GET', /^\/categorias$/, () => ({ estado: 200, cuerpo: [...categorias].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')) })],
    ['POST', /^\/categorias$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const falla = validarTexto(cuerpo.nombre, 'nombre', 80); if (falla) return falla
      if (categorias.some((c) => c.nombre.toLowerCase() === cuerpo.nombre.trim().toLowerCase())) return error(409, 'NOMBRE_DUPLICADO', 'Ya existe una categoría con ese nombre.')
      const nueva = { id: (contadores.categoria += 1), nombre: cuerpo.nombre.trim() }
      categorias.push(nueva)
      return { estado: 201, cuerpo: nueva }
    }],
    ['PATCH', /^\/categorias\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const c = categorias.find((x) => x.id === Number(params[0])); if (!c) return noEncontrado('categoria', Number(params[0]))
      const falla = validarTexto(cuerpo.nombre, 'nombre', 80); if (falla) return falla
      if (categorias.some((x) => x.id !== c.id && x.nombre.toLowerCase() === cuerpo.nombre.trim().toLowerCase())) return error(409, 'NOMBRE_DUPLICADO', 'Ya existe una categoría con ese nombre.')
      c.nombre = cuerpo.nombre.trim()
      return { estado: 200, cuerpo: cuentaCat(c) }
    }],

    ['GET', /^\/productos$/, ({ usuario, consulta }) => {
      const admin = esAdmin(usuario)
      let lista = productos.filter((p) => admin || p.activo)
      if (consulta.q) lista = lista.filter((p) => p.nombre.toLowerCase().includes(consulta.q.toLowerCase()))
      if (consulta.categoria_id) lista = lista.filter((p) => p.categoria_id === Number(consulta.categoria_id))
      if (admin && consulta.activo) lista = lista.filter((p) => String(p.activo) === consulta.activo)
      lista = [...lista].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
      const pagina = paginar(lista, consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map((p) => salidaProducto(p, admin)) } }
    }],
    ['GET', /^\/productos\/(\d+)$/, ({ usuario, params }) => {
      const admin = esAdmin(usuario)
      const p = productos.find((x) => x.id === Number(params[0]))
      if (!p || (!admin && !p.activo)) return noEncontrado('producto', Number(params[0]))
      const vs = variantes.filter((v) => v.producto_id === p.id).sort((a, b) => a.sku.localeCompare(b.sku))
      return { estado: 200, cuerpo: { ...salidaProducto(p, admin), variantes: vs.map((v) => salidaVariante(v, admin)) } }
    }],
    ['POST', /^\/productos$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const falla = validarTexto(cuerpo.nombre, 'nombre', 150) ?? validarPrecios(cuerpo)
      if (falla) return falla
      if (!categorias.some((c) => c.id === cuerpo.categoria_id)) return noEncontrado('categoria', cuerpo.categoria_id)
      const nuevo = { id: (contadores.producto += 1), nombre: cuerpo.nombre.trim(), descripcion: cuerpo.descripcion ?? null, categoria_id: cuerpo.categoria_id, precio_venta: aTexto(centavos(cuerpo.precio_venta)), precio_costo: aTexto(centavos(cuerpo.precio_costo)), activo: true }
      productos.push(nuevo)
      return { estado: 201, cuerpo: salidaProducto(nuevo, true) }
    }],
    ['PATCH', /^\/productos\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const p = productos.find((x) => x.id === Number(params[0])); if (!p) return noEncontrado('producto', Number(params[0]))
      const falla = validarPrecios(cuerpo, p); if (falla) return falla
      for (const campo of ['nombre', 'descripcion', 'categoria_id', 'precio_costo', 'precio_venta', 'activo']) {
        if (campo in cuerpo) p[campo] = campo.startsWith('precio') ? aTexto(centavos(cuerpo[campo])) : cuerpo[campo]
      }
      return { estado: 200, cuerpo: salidaProducto(p, true) }
    }],
    ['POST', /^\/productos\/(\d+)\/variantes$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const p = productos.find((x) => x.id === Number(params[0])); if (!p) return noEncontrado('producto', Number(params[0]))
      const falla = validarTexto(cuerpo.sku, 'sku', 40) ?? validarTexto(cuerpo.talla, 'talla', 20) ?? validarTexto(cuerpo.color, 'color', 30)
      if (falla) return falla
      const sku = cuerpo.sku.trim().toUpperCase()
      if (variantes.some((v) => v.sku === sku)) return error(409, 'SKU_DUPLICADO', 'Ya existe una variante con ese SKU.')
      if (variantes.some((v) => v.producto_id === p.id && v.talla.toLowerCase() === cuerpo.talla.trim().toLowerCase() && v.color.toLowerCase() === cuerpo.color.trim().toLowerCase())) return error(409, 'VARIANTE_DUPLICADA', 'Ya existe esa talla y color para el producto.')
      const v = { id: (contadores.variante += 1), sku, producto_id: p.id, talla: cuerpo.talla.trim(), color: cuerpo.color.trim(), stock: 0, stock_minimo: cuerpo.stock_minimo ?? 0 }
      variantes.push(v)
      if (cuerpo.stock_inicial > 0) movimiento(v, 'inventario_inicial', cuerpo.stock_inicial, 'Inventario inicial', usuario)
      return { estado: 201, cuerpo: salidaVariante(v, true) }
    }],

    ['GET', /^\/variantes$/, ({ usuario, consulta }) => {
      const admin = esAdmin(usuario)
      if (consulta.stock_bajo !== undefined && !admin) return error(403, 'PERMISO_DENEGADO', 'Tu rol no puede usar este filtro.')
      let lista = variantes.filter((v) => admin || productos.find((p) => p.id === v.producto_id).activo)
      if (consulta.q) {
        const q = consulta.q.toLowerCase()
        lista = lista.filter((v) => v.sku.toLowerCase().includes(q) || productos.find((p) => p.id === v.producto_id).nombre.toLowerCase().includes(q))
      }
      lista = [...lista].sort((a, b) => a.sku.localeCompare(b.sku))
      const pagina = paginar(lista, consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map((v) => salidaVariante(v, admin)) } }
    }],
    ['GET', /^\/variantes\/(\d+)$/, ({ usuario, params }) => {
      const v = variantes.find((x) => x.id === Number(params[0])); if (!v) return noEncontrado('variante', Number(params[0]))
      return { estado: 200, cuerpo: salidaVariante(v, esAdmin(usuario)) }
    }],
    ['PATCH', /^\/variantes\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const v = variantes.find((x) => x.id === Number(params[0])); if (!v) return noEncontrado('variante', Number(params[0]))
      if ('stock' in cuerpo) return invalido('stock', 'El stock no se edita a mano.')
      if (cuerpo.sku && variantes.some((x) => x.id !== v.id && x.sku === cuerpo.sku.trim().toUpperCase())) return error(409, 'SKU_DUPLICADO', 'Ya existe una variante con ese SKU.')
      const talla = (cuerpo.talla ?? v.talla).trim().toLowerCase()
      const color = (cuerpo.color ?? v.color).trim().toLowerCase()
      if (variantes.some((x) => x.id !== v.id && x.producto_id === v.producto_id && x.talla.toLowerCase() === talla && x.color.toLowerCase() === color)) return error(409, 'VARIANTE_DUPLICADA', 'Ya existe esa talla y color para el producto.')
      if (cuerpo.sku) v.sku = cuerpo.sku.trim().toUpperCase()
      for (const campo of ['talla', 'color', 'stock_minimo']) if (campo in cuerpo) v[campo] = typeof cuerpo[campo] === 'string' ? cuerpo[campo].trim() : cuerpo[campo]
      return { estado: 200, cuerpo: salidaVariante(v, true) }
    }],

    ['GET', /^\/proveedores$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      let lista = proveedores
      if (consulta.activo) lista = lista.filter((p) => String(p.activo) === consulta.activo)
      return { estado: 200, cuerpo: paginar([...lista].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')), consulta) }
    }],
    ['POST', /^\/proveedores$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const falla = validarTexto(cuerpo.nombre, 'nombre', 150); if (falla) return falla
      const nuevo = { id: (contadores.proveedor += 1), nombre: cuerpo.nombre.trim(), contacto: cuerpo.contacto ?? null, telefono: cuerpo.telefono ?? null, email: cuerpo.email ?? null, activo: true }
      proveedores.push(nuevo)
      return { estado: 201, cuerpo: nuevo }
    }],
    ['PATCH', /^\/proveedores\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const p = proveedores.find((x) => x.id === Number(params[0])); if (!p) return noEncontrado('proveedor', Number(params[0]))
      Object.assign(p, cuerpo)
      return { estado: 200, cuerpo: p }
    }],

    ['GET', /^\/compras$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      if (consulta.desde && consulta.hasta && consulta.desde > consulta.hasta) return invalido('hasta', 'No puede ser anterior a desde.')
      let lista = compras
      if (consulta.proveedor_id) lista = lista.filter((c) => c.proveedor_id === Number(consulta.proveedor_id))
      if (consulta.desde) lista = lista.filter((c) => c.fecha.slice(0, 10) >= consulta.desde)
      if (consulta.hasta) lista = lista.filter((c) => c.fecha.slice(0, 10) <= consulta.hasta)
      const pagina = paginar([...lista].sort((a, b) => b.id - a.id), consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map((c) => salidaCompra(c, false)) } }
    }],
    ['GET', /^\/compras\/(\d+)$/, ({ usuario, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const c = compras.find((x) => x.id === Number(params[0])); if (!c) return noEncontrado('compra', Number(params[0]))
      return { estado: 200, cuerpo: salidaCompra(c, true) }
    }],
    ['POST', /^\/compras$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      if (!proveedores.some((p) => p.id === cuerpo.proveedor_id)) return noEncontrado('proveedor', cuerpo.proveedor_id)
      const ids = cuerpo.articulos.map((a) => a.variante_id)
      if (new Set(ids).size !== ids.length) return invalido('articulos', 'Una variante no puede repetirse en la misma compra.')
      for (const [i, a] of cuerpo.articulos.entries()) {
        if (!DINERO.test(String(a.costo_unitario))) return invalido(`articulos.${i}.costo_unitario`, 'Use un monto positivo con hasta 2 decimales, por ejemplo 45.50.')
      }
      const faltante = ids.find((id) => !variantes.some((v) => v.id === id)); if (faltante) return noEncontrado('variante', faltante)
      const compra = { id: (contadores.compra += 1), proveedor_id: cuerpo.proveedor_id, usuario: { id: usuario.id, nombre: usuario.nombre }, fecha: ISO('2026-12-14'), numero_documento: cuerpo.numero_documento ?? null, notas: cuerpo.notas ?? null, articulos: cuerpo.articulos }
      compras.push(compra)
      for (const a of cuerpo.articulos) movimiento(variantes.find((v) => v.id === a.variante_id), 'entrada_compra', a.cantidad, `Compra #${compra.id}`, usuario, { compra_id: compra.id })
      return { estado: 201, cuerpo: salidaCompra(compra, true) }
    }],

    ['GET', /^\/inventario\/movimientos$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      if (consulta.desde && consulta.hasta && consulta.desde > consulta.hasta) return invalido('hasta', 'No puede ser anterior a desde.')
      let lista = movimientos
      if (consulta.variante_id) lista = lista.filter((m) => m.variante_id === Number(consulta.variante_id))
      if (consulta.tipo) lista = lista.filter((m) => m.tipo === consulta.tipo)
      if (consulta.usuario_id) lista = lista.filter((m) => m.usuario.id === Number(consulta.usuario_id))
      if (consulta.desde) lista = lista.filter((m) => m.fecha.slice(0, 10) >= consulta.desde)
      if (consulta.hasta) lista = lista.filter((m) => m.fecha.slice(0, 10) <= consulta.hasta)
      const pagina = paginar([...lista].sort((a, b) => b.id - a.id), consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map(salidaMovimiento) } }
    }],
    ['POST', /^\/inventario\/ajustes$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      if (typeof cuerpo.motivo !== 'string' || !cuerpo.motivo.trim()) return invalido('motivo', 'El motivo no puede estar vacío.')
      const v = variantes.find((x) => x.id === cuerpo.variante_id); if (!v) return noEncontrado('variante', cuerpo.variante_id)
      if (cuerpo.tipo === 'conteo') {
        if (cuerpo.stock_contado === v.stock) return error(422, 'SIN_DIFERENCIA', 'El conteo coincide con el stock del sistema.')
        const m = movimiento(v, 'ajuste_conteo', cuerpo.stock_contado - v.stock, cuerpo.motivo.trim(), usuario)
        return { estado: 201, cuerpo: { movimiento: salidaMovimiento(m), stock: v.stock } }
      }
      if (cuerpo.cantidad > v.stock) return error(409, 'STOCK_INSUFICIENTE', 'No hay stock suficiente.', [{ variante_id: v.id, sku: v.sku, solicitado: cuerpo.cantidad, disponible: v.stock }])
      const m = movimiento(v, cuerpo.tipo === 'dano' ? 'ajuste_dano' : 'ajuste_extravio', -cuerpo.cantidad, cuerpo.motivo.trim(), usuario)
      return { estado: 201, cuerpo: { movimiento: salidaMovimiento(m), stock: v.stock } }
    }],
  ]
  function cuentaCat(c) { return { id: c.id, nombre: c.nombre } }

  // Atiende una solicitud: { metodo, ruta ('/productos'), consulta, cuerpo, token } -> { estado, cuerpo }
  function responder({ metodo, ruta, consulta = {}, cuerpo, token }) {
    registro.push({ metodo, ruta, consulta, cuerpo, token })
    const forzado = forzados.find((f) => f.metodo === metodo && f.patron.test(ruta) && f.veces !== 0)
    if (forzado) {
      if (forzado.veces > 0) forzado.veces -= 1
      return forzado.respuesta
    }
    for (const [m, patron, manejador, opciones] of rutas) {
      const coincide = patron.exec(ruta)
      if (m !== metodo || !coincide) continue
      let usuario = null
      if (!opciones?.publica) {
        if (!token) return error(401, 'NO_AUTENTICADO', 'Falta iniciar sesión.')
        if (token === 'token-vencido') return error(401, 'TOKEN_VENCIDO', 'La sesión venció.')
        if (token === 'token-inactivo') return error(403, 'USUARIO_INACTIVO', 'El usuario está desactivado.')
        const correo = TOKENS[token]
        if (!correo) return error(401, 'TOKEN_INVALIDO', 'El token no es válido.')
        const { password, ...publico } = USUARIOS[correo] // eslint-disable-line no-unused-vars
        usuario = publico
      }
      return manejador({ consulta, cuerpo, usuario, params: coincide.slice(1) })
    }
    return error(404, 'NO_ENCONTRADO', 'El recurso no existe.')
  }

  return {
    responder,
    solicitudes: registro,
    datos: { categorias, productos, variantes, proveedores, compras, movimientos },
    // Hace que las próximas `veces` solicitudes (-1 = siempre) a esa ruta devuelvan `respuesta`.
    forzar(metodo, patron, respuesta, veces = -1) {
      forzados.push({ metodo, patron, respuesta, veces })
    },
    limpiarForzados() {
      forzados.length = 0
    },
    error,
  }
}

// Conecta la API falsa a un `page` de Playwright. Cualquier ruta /api sin manejar falla la prueba a gritos.
export async function instalarApiFalsa(page, api, { retardoMs = 0 } = {}) {
  await page.route((url) => url.pathname.startsWith('/api/'), async (ruta) => {
    const peticion = ruta.request()
    const url = new URL(peticion.url())
    const consulta = Object.fromEntries(url.searchParams.entries())
    const autorizacion = peticion.headers().authorization ?? ''
    let cuerpo
    try {
      cuerpo = peticion.postDataJSON() ?? undefined
    } catch {
      cuerpo = undefined
    }
    const resultado = api.responder({
      metodo: peticion.method(),
      ruta: url.pathname.replace(/^\/api/, ''),
      consulta,
      cuerpo,
      token: autorizacion.replace(/^Bearer /, '') || null,
    })
    if (retardoMs) await new Promise((r) => setTimeout(r, retardoMs))
    if (resultado === 'caida') return ruta.abort('connectionrefused')
    return ruta.fulfill({ status: resultado.estado, contentType: 'application/json', body: JSON.stringify(resultado.cuerpo) })
  })
}
