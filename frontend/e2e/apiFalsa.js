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
  const demoras = [] // { metodo, patron, ms: [..] }: la n-ésima solicitud espera ms[n] milisegundos antes de responder
  const perdidas = [] // { metodo, patron, veces, respuesta }: se atiende (con sus efectos) pero la respuesta nunca llega (o llega `respuesta`, p. ej. un 504)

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

  // ---- Ventas, devoluciones y promociones (specs/api.md secciones 7 y 8). "Hoy" del reloj falso: 2026-12-14. ----
  const HOY = '2026-12-14'
  const ITBMS_CENT = 700 // 7.00 %, en centésimas de punto
  const promociones = [
    { id: 4, nombre: 'Camisetas 10 %', descuento_pct: '10.00', fecha_inicio: '2026-12-01', fecha_fin: '2026-12-31', categoria_id: cat('Camisetas').id, activa: true },
    { id: 5, nombre: 'Liquidación de jeans', descuento_pct: '15.00', fecha_inicio: '2026-11-01', fecha_fin: '2026-11-30', categoria_id: cat('Jeans').id, activa: true },
    { id: 6, nombre: 'Fin de año en toda la tienda', descuento_pct: '5.00', fecha_inicio: '2026-12-10', fecha_fin: '2026-12-20', categoria_id: null, activa: false },
  ]
  const ventas = []
  const devoluciones = []
  const contadoresVD = { venta: 101, detalle: 200, devolucion: 7, promocion: 6 }

  const esVigente = (p) => p.activa && p.fecha_inicio <= HOY && HOY <= p.fecha_fin
  const pctCent = (texto) => Math.round(Number(texto) * 100)
  // Redondeo comercial (half up) de num / den con enteros no negativos.
  const redondear = (num, den) => Math.floor((2 * num + den) / (2 * den))
  const salidaPromocionCorta = (p) => ({ id: p.id, nombre: p.nombre, descuento_pct: p.descuento_pct })
  const salidaPromocion = (p) => ({
    id: p.id, nombre: p.nombre, descuento_pct: p.descuento_pct, fecha_inicio: p.fecha_inicio, fecha_fin: p.fecha_fin,
    categoria: p.categoria_id === null ? null : cuentaCat(categorias.find((c) => c.id === p.categoria_id)), activa: p.activa, vigente: esVigente(p),
  })
  function elegirPromocion(producto) {
    const aplicables = promociones.filter((p) => esVigente(p) && (p.categoria_id === null || p.categoria_id === producto.categoria_id))
    aplicables.sort((a, b) => pctCent(b.descuento_pct) - pctCent(a.descuento_pct) || a.id - b.id)
    return aplicables[0] ?? null
  }
  const soloClaves = (objeto, permitidas) => Object.keys(objeto).find((k) => !permitidas.includes(k))

  // RN-12: devuelve { error } o { lineas, totales }. No toca el stock.
  function calcularVenta(cuerpo) {
    if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) return { error: invalido('cuerpo', 'Debe ser un objeto.') }
    const extra = soloClaves(cuerpo, ['articulos', 'notas'])
    if (extra) return { error: invalido(extra, 'Campo no permitido.') }
    if (!Array.isArray(cuerpo.articulos) || cuerpo.articulos.length < 1 || cuerpo.articulos.length > 200) return { error: invalido('articulos', 'Debe llevar de 1 a 200 artículos.') }
    if (cuerpo.notas !== undefined && cuerpo.notas !== null && (typeof cuerpo.notas !== 'string' || cuerpo.notas.length > 2000)) return { error: invalido('notas', 'Texto no válido.') }
    for (const [i, a] of cuerpo.articulos.entries()) {
      const sobra = soloClaves(a ?? {}, ['variante_id', 'cantidad'])
      if (sobra) return { error: invalido(`articulos.${i}.${sobra}`, 'Campo no permitido.') }
      if (!Number.isInteger(a.variante_id) || a.variante_id < 1) return { error: invalido(`articulos.${i}.variante_id`, 'Debe ser un entero positivo.') }
      if (!Number.isInteger(a.cantidad) || a.cantidad < 1) return { error: invalido(`articulos.${i}.cantidad`, 'Debe ser un entero de 1 o más.') }
    }
    const ids = cuerpo.articulos.map((a) => a.variante_id)
    if (new Set(ids).size !== ids.length) return { error: invalido('articulos', 'Una variante no puede repetirse en la misma venta.') }
    const faltante = ids.find((id) => !variantes.some((v) => v.id === id))
    if (faltante) return { error: noEncontrado('variante', faltante) }
    const pares = cuerpo.articulos.map((a) => {
      const v = variantes.find((x) => x.id === a.variante_id)
      return { a, v, p: productos.find((x) => x.id === v.producto_id) }
    })
    const inactivas = pares.filter(({ p }) => !p.activo)
    if (inactivas.length) return { error: error(409, 'PRODUCTO_INACTIVO', 'Hay productos que ya no están a la venta.', inactivas.map(({ v, p }) => ({ variante_id: v.id, sku: v.sku, producto: p.nombre }))) }
    const sinStock = pares.filter(({ a, v }) => a.cantidad > v.stock)
    if (sinStock.length) return { error: error(409, 'STOCK_INSUFICIENTE', 'No hay stock suficiente.', sinStock.map(({ a, v }) => ({ variante_id: v.id, sku: v.sku, solicitado: a.cantidad, disponible: v.stock }))) }

    let subtotal = 0
    let descuentoTotal = 0
    const lineas = pares.map(({ a, v, p }) => {
      const precio = centavos(p.precio_venta)
      const costo = centavos(p.precio_costo)
      const bruto = precio * a.cantidad
      const promo = elegirPromocion(p)
      const pct = promo ? pctCent(promo.descuento_pct) : 0
      const calculado = redondear(bruto * pct, 10000)
      const tope = bruto - costo * a.cantidad
      const descuento = Math.min(calculado, tope)
      subtotal += bruto
      descuentoTotal += descuento
      return {
        variante_id: v.id, sku: v.sku, producto: p.nombre, talla: v.talla, color: v.color, cantidad: a.cantidad,
        precio_unitario: aTexto(precio), costo_unitario: aTexto(costo),
        promocion: promo ? salidaPromocionCorta(promo) : null,
        descuento_pct: promo ? promo.descuento_pct : '0.00', descuento_monto: aTexto(descuento), descuento_limitado: descuento < calculado,
        cantidad_devuelta: 0, importe_bruto: aTexto(bruto), importe_neto: aTexto(bruto - descuento),
      }
    })
    const base = subtotal - descuentoTotal
    const itbms = redondear(base * ITBMS_CENT, 10000)
    return {
      lineas,
      totales: { subtotal: aTexto(subtotal), descuento_total: aTexto(descuentoTotal), base_imponible: aTexto(base), itbms_pct: '7.00', itbms: aTexto(itbms), total: aTexto(base + itbms) },
      notas: typeof cuerpo.notas === 'string' && cuerpo.notas.trim() ? cuerpo.notas.trim() : null,
    }
  }
  // El vendedor nunca recibe costo_unitario ni descuento_limitado (RN-09).
  const vistaLinea = (l, admin) => {
    const { costo_unitario, descuento_limitado, _devuelta, _base_reembolsada, ...resto } = l // eslint-disable-line no-unused-vars
    return admin ? { ...resto, costo_unitario, descuento_limitado, cantidad_devuelta: _devuelta ?? l.cantidad_devuelta } : { ...resto, cantidad_devuelta: _devuelta ?? l.cantidad_devuelta }
  }
  const salidaVenta = (v, admin, conArticulos) => {
    const { lineas, _itbms_reembolsado, ...cabecera } = v // eslint-disable-line no-unused-vars
    return conArticulos ? { ...cabecera, articulos: lineas.map((l) => vistaLinea(l, admin)) } : cabecera
  }
  function guardarVenta({ lineas, totales, notas }, usuario, id = (contadoresVD.venta += 1)) {
    const venta = {
      id, fecha: ISO('2026-12-14', '15:30:00'), usuario: { id: usuario.id, nombre: usuario.nombre }, ...totales, notas,
      lineas: lineas.map((l) => ({ id: (contadoresVD.detalle += 1), ...l, _devuelta: 0, _base_reembolsada: 0 })), _itbms_reembolsado: 0,
    }
    ventas.push(venta)
    return venta
  }
  // RN-15: reembolso acumulado con los valores congelados de la venta.
  function registrarDevolucion(venta, pedidos, motivo, usuario, { id, semilla = false } = {}) {
    let montoBase = 0
    const salida = pedidos.map(({ linea, cantidad }) => {
      linea._devuelta += cantidad
      const acumulada = redondear(centavos(linea.importe_neto) * linea._devuelta, linea.cantidad)
      const ahora = acumulada - linea._base_reembolsada
      linea._base_reembolsada = acumulada
      montoBase += ahora
      return { detalle_venta_id: linea.id, variante_id: linea.variante_id, sku: linea.sku, cantidad, monto_base: aTexto(ahora) }
    })
    const baseAcumVenta = venta.lineas.reduce((suma, l) => suma + l._base_reembolsada, 0)
    const itbmsAcum = redondear(baseAcumVenta * pctCent(venta.itbms_pct), 10000)
    const montoItbms = itbmsAcum - venta._itbms_reembolsado
    venta._itbms_reembolsado = itbmsAcum
    const devolucion = {
      id: id ?? (contadoresVD.devolucion += 1), venta_id: venta.id, fecha: ISO('2026-12-15', '10:00:00'), usuario: { id: usuario.id, nombre: usuario.nombre }, motivo,
      monto_base: aTexto(montoBase), monto_itbms: aTexto(montoItbms), monto_reembolso: aTexto(montoBase + montoItbms), articulos: salida,
    }
    devoluciones.push(devolucion)
    if (!semilla) {
      for (const { linea, cantidad } of pedidos) {
        movimiento(variantes.find((v) => v.id === linea.variante_id), 'devolucion', cantidad, `Devolución #${devolucion.id}: ${motivo}`, usuario, { devolucion_id: devolucion.id })
      }
    }
    return devolucion
  }
  // Ventas de ejemplo: la 101 es el ejemplo A de RN-12 con 1 camiseta ya devuelta (ejemplo B de RN-15).
  const ventaA = guardarVenta(calcularVenta({ articulos: [{ variante_id: 12, cantidad: 2 }, { variante_id: 15, cantidad: 1 }] }), luis, 101)
  guardarVenta(calcularVenta({ articulos: [{ variante_id: 13, cantidad: 1 }] }), luis, 100)
  registrarDevolucion(ventaA, [{ linea: ventaA.lineas[0], cantidad: 1 }], 'Talla equivocada', luis, { id: 7, semilla: true })
  const salidaDevolucion = (d, conArticulos) => {
    const { articulos, ...cabecera } = d
    return conArticulos ? { ...cabecera, articulos } : cabecera
  }
  const fueraDeRango = (consulta) => (consulta.desde && consulta.hasta && consulta.desde > consulta.hasta ? invalido('hasta', 'No puede ser anterior a desde.') : null)
  const FECHA = /^\d{4}-\d{2}-\d{2}$/
  const fechaReal = (t) => FECHA.test(t ?? '') && !Number.isNaN(Date.parse(`${t}T00:00:00Z`)) && new Date(`${t}T00:00:00Z`).toISOString().slice(0, 10) === t
  function validarPromocion(cuerpo, actual = null) {
    const permitidas = ['nombre', 'descuento_pct', 'fecha_inicio', 'fecha_fin', 'categoria_id', ...(actual ? ['activa'] : [])]
    const extra = soloClaves(cuerpo, permitidas)
    if (extra) return invalido(extra, 'Campo no permitido.')
    if (actual && Object.keys(cuerpo).length === 0) return invalido('cuerpo', 'No hay nada que cambiar.')
    if (!actual || 'nombre' in cuerpo) {
      const falla = validarTexto(cuerpo.nombre, 'nombre', 100); if (falla) return falla
    }
    if (!actual || 'descuento_pct' in cuerpo) {
      const t = cuerpo.descuento_pct
      if (typeof t !== 'string' || !/^\d{1,3}(\.\d{1,2})?$/.test(t.trim()) || Number(t) <= 0 || Number(t) > 100) return invalido('descuento_pct', 'Debe ser mayor que 0 y como máximo 100, con hasta 2 decimales.')
    }
    for (const campo of ['fecha_inicio', 'fecha_fin']) {
      if ((!actual || campo in cuerpo) && !fechaReal(cuerpo[campo])) return invalido(campo, 'Use una fecha real con formato AAAA-MM-DD.')
    }
    if ('activa' in cuerpo && typeof cuerpo.activa !== 'boolean') return invalido('activa', 'Debe ser verdadero o falso.')
    const inicio = cuerpo.fecha_inicio ?? actual?.fecha_inicio
    const fin = cuerpo.fecha_fin ?? actual?.fecha_fin
    if (fin < inicio) return invalido('fecha_fin', 'No puede ser anterior a la fecha de inicio.')
    if (cuerpo.categoria_id !== undefined && cuerpo.categoria_id !== null && !categorias.some((c) => c.id === cuerpo.categoria_id)) return noEncontrado('categoria', cuerpo.categoria_id)
    return null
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

    ['POST', /^\/ventas\/calcular$/, ({ usuario, cuerpo }) => {
      const r = calcularVenta(cuerpo); if (r.error) return r.error
      return { estado: 200, cuerpo: { usuario: { id: usuario.id, nombre: usuario.nombre }, notas: r.notas, ...r.totales, articulos: r.lineas.map((l) => vistaLinea(l, esAdmin(usuario))) } }
    }],
    ['POST', /^\/ventas$/, ({ usuario, cuerpo }) => {
      const r = calcularVenta(cuerpo); if (r.error) return r.error
      const venta = guardarVenta(r, usuario)
      for (const l of venta.lineas) movimiento(variantes.find((v) => v.id === l.variante_id), 'venta', -l.cantidad, `Venta #${venta.id}`, usuario, { venta_id: venta.id })
      return { estado: 201, cuerpo: salidaVenta(venta, esAdmin(usuario), true) }
    }],
    ['GET', /^\/ventas$/, ({ usuario, consulta }) => {
      const mal = fueraDeRango(consulta); if (mal) return mal
      let lista = ventas
      if (consulta.usuario_id) lista = lista.filter((v) => v.usuario.id === Number(consulta.usuario_id))
      if (consulta.desde) lista = lista.filter((v) => v.fecha.slice(0, 10) >= consulta.desde)
      if (consulta.hasta) lista = lista.filter((v) => v.fecha.slice(0, 10) <= consulta.hasta)
      const pagina = paginar([...lista].sort((a, b) => b.id - a.id), consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map((v) => salidaVenta(v, esAdmin(usuario), false)) } }
    }],
    ['GET', /^\/ventas\/(\d+)$/, ({ usuario, params }) => {
      const v = ventas.find((x) => x.id === Number(params[0])); if (!v) return noEncontrado('venta', Number(params[0]))
      return { estado: 200, cuerpo: salidaVenta(v, esAdmin(usuario), true) }
    }],

    ['POST', /^\/devoluciones$/, ({ usuario, cuerpo }) => {
      const extra = soloClaves(cuerpo ?? {}, ['venta_id', 'motivo', 'prendas_en_buen_estado', 'articulos'])
      if (extra) return invalido(extra, 'Campo no permitido.')
      if (!Number.isInteger(cuerpo.venta_id) || cuerpo.venta_id < 1) return invalido('venta_id', 'Debe ser un entero positivo.')
      const motivo = typeof cuerpo.motivo === 'string' ? cuerpo.motivo.trim() : ''
      if (!motivo || motivo.length > 150) return invalido('motivo', 'El motivo es obligatorio y admite hasta 150 caracteres.')
      if (cuerpo.prendas_en_buen_estado !== true) return invalido('prendas_en_buen_estado', 'Solo se aceptan prendas en buen estado.')
      if (!Array.isArray(cuerpo.articulos) || cuerpo.articulos.length < 1) return invalido('articulos', 'Debe llevar al menos un artículo.')
      const repetidos = cuerpo.articulos.map((a) => a.detalle_venta_id)
      if (new Set(repetidos).size !== repetidos.length) return invalido('articulos', 'Un artículo no puede repetirse.')
      for (const [i, a] of cuerpo.articulos.entries()) {
        if (soloClaves(a, ['detalle_venta_id', 'cantidad'])) return invalido(`articulos.${i}`, 'Campo no permitido.')
        if (!Number.isInteger(a.cantidad) || a.cantidad < 1) return invalido(`articulos.${i}.cantidad`, 'Debe ser un entero de 1 o más.')
      }
      const venta = ventas.find((v) => v.id === cuerpo.venta_id); if (!venta) return noEncontrado('venta', cuerpo.venta_id)
      const pedidos = []
      for (const a of cuerpo.articulos) {
        const linea = venta.lineas.find((l) => l.id === a.detalle_venta_id)
        if (!linea) return invalido('articulos', 'Un artículo no pertenece a esa venta.')
        pedidos.push({ linea, cantidad: a.cantidad })
      }
      const excede = pedidos.filter(({ linea, cantidad }) => linea._devuelta + cantidad > linea.cantidad).sort((a, b) => a.linea.id - b.linea.id)
      if (excede.length) {
        return error(409, 'DEVOLUCION_EXCEDE_VENDIDO', 'La devolución supera lo vendido.', excede.map(({ linea, cantidad }) => ({ detalle_venta_id: linea.id, vendido: linea.cantidad, ya_devuelto: linea._devuelta, solicitado: cantidad })))
      }
      return { estado: 201, cuerpo: salidaDevolucion(registrarDevolucion(venta, pedidos, motivo, usuario), true) }
    }],
    ['GET', /^\/devoluciones$/, ({ consulta }) => {
      let lista = devoluciones
      if (consulta.venta_id) lista = lista.filter((d) => d.venta_id === Number(consulta.venta_id))
      const pagina = paginar([...lista].sort((a, b) => b.id - a.id), consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map((d) => salidaDevolucion(d, false)) } }
    }],
    ['GET', /^\/devoluciones\/(\d+)$/, ({ params }) => {
      const d = devoluciones.find((x) => x.id === Number(params[0])); if (!d) return noEncontrado('devolucion', Number(params[0]))
      return { estado: 200, cuerpo: salidaDevolucion(d, true) }
    }],

    ['GET', /^\/promociones\/vigentes$/, () => ({
      estado: 200,
      cuerpo: promociones.filter(esVigente).sort((a, b) => pctCent(b.descuento_pct) - pctCent(a.descuento_pct) || a.id - b.id).map(salidaPromocion),
    })],
    ['GET', /^\/promociones$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      let lista = promociones
      if (consulta.activa) lista = lista.filter((p) => String(p.activa) === consulta.activa)
      if (consulta.vigente) lista = lista.filter((p) => String(esVigente(p)) === consulta.vigente)
      const pagina = paginar([...lista].sort((a, b) => b.id - a.id), consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map(salidaPromocion) } }
    }],
    ['POST', /^\/promociones$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const falla = validarPromocion(cuerpo); if (falla) return falla
      const nueva = {
        id: (contadoresVD.promocion += 1), nombre: cuerpo.nombre.trim(), descuento_pct: (Math.round(Number(cuerpo.descuento_pct) * 100) / 100).toFixed(2),
        fecha_inicio: cuerpo.fecha_inicio, fecha_fin: cuerpo.fecha_fin, categoria_id: cuerpo.categoria_id ?? null, activa: true,
      }
      promociones.push(nueva)
      return { estado: 201, cuerpo: salidaPromocion(nueva) }
    }],
    ['PATCH', /^\/promociones\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const p = promociones.find((x) => x.id === Number(params[0])); if (!p) return noEncontrado('promocion', Number(params[0]))
      const falla = validarPromocion(cuerpo, p); if (falla) return falla
      for (const campo of ['nombre', 'fecha_inicio', 'fecha_fin', 'categoria_id', 'activa']) if (campo in cuerpo) p[campo] = campo === 'nombre' ? cuerpo[campo].trim() : cuerpo[campo]
      if ('descuento_pct' in cuerpo) p.descuento_pct = (Math.round(Number(cuerpo.descuento_pct) * 100) / 100).toFixed(2)
      return { estado: 200, cuerpo: salidaPromocion(p) }
    }],
  ]
  function cuentaCat(c) { return { id: c.id, nombre: c.nombre } }

  // Atiende una solicitud: { metodo, ruta ('/productos'), consulta, cuerpo, token } -> { estado, cuerpo, demoraMs? } o 'caida'
  function responder(solicitud) {
    const { metodo, ruta } = solicitud
    const demora = demoras.find((d) => d.metodo === metodo && d.patron.test(ruta) && d.ms.length > 0)?.ms.shift()
    const perdida = perdidas.find((f) => f.metodo === metodo && f.patron.test(ruta) && f.veces !== 0)
    const resultado = atender(solicitud)
    if (perdida) {
      if (perdida.veces > 0) perdida.veces -= 1
      return perdida.respuesta ?? 'caida'
    }
    return demora && typeof resultado === 'object' ? { ...resultado, demoraMs: demora } : resultado
  }

  function atender({ metodo, ruta, consulta = {}, cuerpo, token }) {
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
    datos: { categorias, productos, variantes, proveedores, compras, movimientos, promociones, ventas, devoluciones },
    // Hace que las próximas `veces` solicitudes (-1 = siempre) a esa ruta devuelvan `respuesta`.
    forzar(metodo, patron, respuesta, veces = -1) {
      forzados.push({ metodo, patron, respuesta, veces })
    },
    // La n-ésima solicitud a esa ruta tarda ms[n] milisegundos (para probar respuestas que llegan fuera de orden).
    demorar(metodo, patron, ms) {
      demoras.push({ metodo, patron, ms: [...ms] })
    },
    // La solicitud se atiende (la venta SÍ se guarda) pero la respuesta no llega: el navegador ve un fallo de red.
    perderRespuesta(metodo, patron, veces = 1, respuesta = null) {
      perdidas.push({ metodo, patron, veces, respuesta })
    },
    limpiarForzados() {
      forzados.length = 0
      perdidas.length = 0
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
    const espera = retardoMs + (resultado?.demoraMs ?? 0)
    if (espera) await new Promise((r) => setTimeout(r, espera))
    if (resultado === 'caida') return ruta.abort('connectionrefused')
    return ruta.fulfill({ status: resultado.estado, contentType: 'application/json', body: JSON.stringify(resultado.cuerpo) })
  })
}
