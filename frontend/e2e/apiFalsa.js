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
  const perfilAdmin = {} // lo que el administrador cambió en «Mi perfil»
  const vendedores = [
    { id: 2, nombre: 'Luis Mora', email: 'vendedor@percha.test', activo: true, creado_en: ISO('2026-12-01') },
    { id: 3, nombre: 'Rosa Vega', email: 'rosa@percha.test', activo: false, creado_en: ISO('2026-12-02') },
  ]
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

  // ---- Reportes, alertas y asistente (specs/api.md secciones 10 y 11) ----
  // Historia de la tienda anterior a las ventas "vivas" de arriba: [fecha, [[producto, talla, unidades], ...]] (una entrada = una venta).
  // Los reportes suman esto y las ventas y devoluciones reales de la API falsa, así que todo cuadra con las demás pantallas.
  const HISTORIA_VENTAS = [
    ['2026-12-01', [['Camiseta básica', 'M', 3], ['Jean slim', '32', 1]]],
    ['2026-12-02', [['Blusa de lino', 'S', 2]]],
    ['2026-12-02', [['Jean slim', '30', 1], ['Cinturón de cuero', 'Única', 1]]],
    ['2026-12-04', [['Vestido floral', 'M', 1]]],
    ['2026-12-05', [['Camiseta básica', 'L', 4], ['Chaqueta de mezclilla', 'M', 1]]],
    ['2026-12-06', [['Jean slim', '32', 2]]],
    ['2026-12-08', [['Falda plisada', 'S', 2], ['Camiseta básica', 'M', 2]]],
    ['2026-12-10', [['Jean slim', '32', 3], ['Jean slim', '34', 1]]],
    ['2026-12-11', [['Blusa de lino', 'M', 1]]],
    ['2026-12-12', [['Camiseta básica', 'M', 5], ['Cinturón de cuero', 'Única', 2]]],
    ['2026-12-13', [['Vestido floral', 'S', 2], ['Jean slim', '30', 2]]],
  ]
  // [fecha, producto, talla, unidades]. La del 9 cae en un día sin ventas: ese día el neto es negativo.
  const HISTORIA_DEVOLUCIONES = [
    ['2026-12-09', 'Camiseta básica', 'M', 1],
    ['2026-12-12', 'Jean slim', '32', 1],
  ]
  const productoPorNombre = (nombre) => productos.find((p) => p.nombre === nombre)
  // La historia se vendió con el costo que tenía cada producto al empezar: cambiarlo después no la altera (RN-13).
  const costoCongelado = new Map(productos.map((p) => [p.id, centavos(p.precio_costo)]))
  const conItbms = (bruto) => redondear(bruto * ITBMS_CENT, 10000) + bruto

  // { ventas: [{ fecha, total, lineas }], devoluciones: [{ fecha, reembolso, lineas }] }, con lineas = [{ producto, talla, cantidad }]
  function hechosDeReportes() {
    const lineaVariante = (varianteId, cantidad) => {
      const v = variantes.find((x) => x.id === varianteId)
      return { producto: productos.find((p) => p.id === v.producto_id), talla: v.talla, cantidad }
    }
    const lineasVivas = ventas.flatMap((v) => v.lineas)
    // Ingresos = importe_neto (sin ITBMS); costo = costo_unitario congelado x cantidad (api.md, sección 10).
    const lineaDeHistoria = (nombre, talla, cantidad) => {
      const producto = productoPorNombre(nombre)
      return { producto, talla, cantidad, ingreso: centavos(producto.precio_venta) * cantidad, costo: costoCongelado.get(producto.id) * cantidad }
    }
    return {
      ventas: [
        ...HISTORIA_VENTAS.map(([fecha, items]) => ({
          fecha,
          total: conItbms(items.reduce((suma, [nombre, , c]) => suma + centavos(productoPorNombre(nombre).precio_venta) * c, 0)),
          lineas: items.map(([nombre, talla, cantidad]) => lineaDeHistoria(nombre, talla, cantidad)),
        })),
        ...ventas.map((v) => ({ fecha: v.fecha.slice(0, 10), total: centavos(v.total), lineas: v.lineas.map((l) => ({ ...lineaVariante(l.variante_id, l.cantidad), ingreso: centavos(l.importe_neto), costo: centavos(l.costo_unitario) * l.cantidad })) })),
      ],
      devoluciones: [
        ...HISTORIA_DEVOLUCIONES.map(([fecha, nombre, talla, cantidad]) => ({
          fecha,
          reembolso: conItbms(centavos(productoPorNombre(nombre).precio_venta) * cantidad),
          lineas: [lineaDeHistoria(nombre, talla, cantidad)],
        })),
        ...devoluciones.map((d) => ({ fecha: d.fecha.slice(0, 10), reembolso: centavos(d.monto_reembolso), lineas: d.articulos.map((a) => ({ ...lineaVariante(a.variante_id, a.cantidad), ingreso: centavos(a.monto_base), costo: centavos(lineasVivas.find((l) => l.id === a.detalle_venta_id).costo_unitario) * a.cantidad })) })),
      ],
    }
  }
  const sumarDia = (texto, n) => new Date(Date.parse(`${texto}T00:00:00Z`) + n * 86400000).toISOString().slice(0, 10)
  const diasEntre = (desde, hasta) => Math.round((Date.parse(`${hasta}T00:00:00Z`) - Date.parse(`${desde}T00:00:00Z`)) / 86400000) + 1

  function validarRango(consulta, { topeDias = true } = {}) {
    for (const campo of ['desde', 'hasta']) {
      if (!fechaReal(consulta[campo])) return invalido(campo, 'Es obligatoria y debe ser una fecha real AAAA-MM-DD.')
    }
    if (consulta.desde > consulta.hasta) return invalido('hasta', 'No puede ser anterior a desde.')
    if (topeDias && diasEntre(consulta.desde, consulta.hasta) > 366) return invalido('hasta', 'El rango no puede pasar de 366 días.')
    return null
  }

  function ventasPorDia(desde, hasta) {
    const { ventas: vs, devoluciones: ds } = hechosDeReportes()
    const dias = []
    const suma = { num_ventas: 0, ventas: 0, devoluciones: 0 }
    for (let fecha = desde; fecha <= hasta; fecha = sumarDia(fecha, 1)) {
      const delDia = vs.filter((v) => v.fecha === fecha)
      const ventasTotal = delDia.reduce((s, v) => s + v.total, 0)
      const devolTotal = ds.filter((d) => d.fecha === fecha).reduce((s, d) => s + d.reembolso, 0)
      dias.push({ fecha, num_ventas: delDia.length, ventas_total: aTexto(ventasTotal), devoluciones_total: aTexto(devolTotal), neto: aTexto(ventasTotal - devolTotal) })
      suma.num_ventas += delDia.length
      suma.ventas += ventasTotal
      suma.devoluciones += devolTotal
    }
    return { desde, hasta, dias, totales: { num_ventas: suma.num_ventas, ventas_total: aTexto(suma.ventas), devoluciones_total: aTexto(suma.devoluciones), neto: aTexto(suma.ventas - suma.devoluciones) } }
  }

  // Devuelve { cuerpo } o { falla } (una respuesta de error).
  function masVendidos(consulta) {
    const falla = validarRango(consulta)
    if (falla) return { falla }
    const agrupar = consulta.agrupar_por ?? 'producto'
    if (!['producto', 'talla'].includes(agrupar)) return { falla: invalido('agrupar_por', 'Debe ser producto o talla.') }
    const limite = consulta.limite === undefined ? 10 : Number(consulta.limite)
    if (!Number.isInteger(limite) || limite < 1 || limite > 100) return { falla: invalido('limite', 'Debe ser un entero de 1 a 100.') }
    let categoria = null
    if (consulta.categoria_id !== undefined && consulta.categoria_id !== '') {
      const id = Number(consulta.categoria_id)
      if (!Number.isInteger(id) || id < 1 || id > 2147483647) return { falla: invalido('categoria_id', 'Debe ser un entero positivo.') }
      categoria = categorias.find((c) => c.id === id)
      if (!categoria) return { falla: noEncontrado('categoria', id) }
    }
    const { ventas: vs, devoluciones: ds } = hechosDeReportes()
    const grupos = new Map()
    const sumar = (l, signo) => {
      if (categoria && l.producto.categoria_id !== categoria.id) return
      const llave = agrupar === 'producto' ? l.producto.id : l.talla.toLowerCase()
      const grupo = grupos.get(llave) ?? { clave: agrupar === 'producto' ? l.producto.nombre : l.talla, producto_id: l.producto.id, unidades: 0 }
      if (agrupar === 'talla' && l.talla < grupo.clave) grupo.clave = l.talla
      grupo.unidades += signo * l.cantidad
      grupos.set(llave, grupo)
    }
    for (const v of vs) if (v.fecha >= consulta.desde && v.fecha <= consulta.hasta) v.lineas.forEach((l) => sumar(l, 1))
    for (const d of ds) if (d.fecha >= consulta.desde && d.fecha <= consulta.hasta) d.lineas.forEach((l) => sumar(l, -1))
    const items = [...grupos.values()]
      .filter((g) => g.unidades > 0)
      .sort((a, b) => b.unidades - a.unidades || (agrupar === 'producto' ? a.producto_id - b.producto_id : a.clave < b.clave ? -1 : a.clave > b.clave ? 1 : 0))
      .slice(0, limite)
      .map((g) => (agrupar === 'producto' ? { clave: g.clave, producto_id: g.producto_id, unidades: g.unidades } : { clave: g.clave, unidades: g.unidades }))
    return { cuerpo: { agrupar_por: agrupar, desde: consulta.desde, hasta: consulta.hasta, categoria: categoria ? cuentaCat(categoria) : null, items } }
  }

  // Ganancia por producto y total (sin tope de días). Devuelve { cuerpo } o { falla }.
  function ganancia(consulta) {
    const falla = validarRango(consulta, { topeDias: false })
    if (falla) return { falla }
    const limite = consulta.limite === undefined ? 10 : Number(consulta.limite)
    if (!Number.isInteger(limite) || limite < 1 || limite > 100) return { falla: invalido('limite', 'Debe ser un entero de 1 a 100.') }
    const { ventas: vs, devoluciones: ds } = hechosDeReportes()
    const grupos = new Map()
    const sumar = (l, signo) => {
      const g = grupos.get(l.producto.id) ?? { producto_id: l.producto.id, producto: l.producto.nombre, unidades: 0, ingresos: 0, costo: 0 }
      g.unidades += signo * l.cantidad
      g.ingresos += signo * l.ingreso
      g.costo += signo * l.costo
      grupos.set(l.producto.id, g)
    }
    for (const v of vs) if (v.fecha >= consulta.desde && v.fecha <= consulta.hasta) v.lineas.forEach((l) => sumar(l, 1))
    for (const d of ds) if (d.fecha >= consulta.desde && d.fecha <= consulta.hasta) d.lineas.forEach((l) => sumar(l, -1))
    const todos = [...grupos.values()].sort((a, b) => b.ingresos - b.costo - (a.ingresos - a.costo) || a.producto_id - b.producto_id)
    const total = todos.reduce((t, g) => ({ ingresos: t.ingresos + g.ingresos, costo: t.costo + g.costo }), { ingresos: 0, costo: 0 })
    return {
      cuerpo: {
        desde: consulta.desde,
        hasta: consulta.hasta,
        totales: { ingresos: aTexto(total.ingresos), costo: aTexto(total.costo), ganancia: aTexto(total.ingresos - total.costo) },
        productos: todos.slice(0, limite).map((g) => ({ producto_id: g.producto_id, producto: g.producto, unidades: g.unidades, ingresos: aTexto(g.ingresos), costo: aTexto(g.costo), ganancia: aTexto(g.ingresos - g.costo) })),
      },
    }
  }

  function valorInventario() {
    let costo = 0
    let venta = 0
    let unidades = 0
    for (const v of variantes) {
      const p = productos.find((x) => x.id === v.producto_id)
      costo += v.stock * centavos(p.precio_costo)
      venta += v.stock * centavos(p.precio_venta)
      unidades += v.stock
    }
    return { valor_costo: aTexto(costo), valor_venta: aTexto(venta), unidades, variantes: variantes.length }
  }

  // Alertas: 2 abiertas (una enviada y una fallida) y 21 repuestas, para tener dos páginas en "todas".
  const alertas = []
  alertas.push(
    { id: 23, variante_id: 15, stock_al_emitir: 3, stock_minimo: 3, emitida_en: ISO('2026-12-14', '14:05:00'), estado_envio: 'fallida', error_envio: 'n8n no responde', repuesta_en: null },
    { id: 24, variante_id: 16, stock_al_emitir: 2, stock_minimo: 2, emitida_en: ISO('2026-12-14', '15:30:00'), estado_envio: 'enviada', error_envio: null, repuesta_en: null },
  )
  for (let i = 1; i <= 21; i += 1) {
    const dia = String(i).padStart(2, '0')
    const fallida = i % 7 === 0
    alertas.push({
      id: i, variante_id: variantes[(i * 5) % variantes.length].id, stock_al_emitir: 2 + (i % 2), stock_minimo: 3, emitida_en: ISO(`2026-11-${dia}`, '10:15:00'),
      estado_envio: fallida ? 'fallida' : 'enviada', error_envio: fallida ? 'n8n no responde' : null, repuesta_en: ISO(`2026-11-${String(Math.min(i + 3, 30)).padStart(2, '0')}`, '16:40:00'),
    })
  }
  const salidaAlerta = (a) => {
    const v = variantes.find((x) => x.id === a.variante_id)
    const p = productos.find((x) => x.id === v.producto_id)
    return { id: a.id, variante_id: v.id, sku: v.sku, producto: p.nombre, talla: v.talla, color: v.color, stock_al_emitir: a.stock_al_emitir, stock_minimo: a.stock_minimo, emitida_en: a.emitida_en, estado_envio: a.estado_envio, error_envio: a.error_envio, repuesta_en: a.repuesta_en }
  }

  // Asistente: responde por palabras clave con el resultado real de la herramienta (el mismo JSON de los reportes). Cada pregunta es independiente.
  const sinAcentos = (t) => t.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
  const MES = { desde: '2026-12-01', hasta: '2026-12-31' }
  const itemMcp = (v) => {
    const p = productos.find((x) => x.id === v.producto_id)
    return { variante_id: v.id, sku: v.sku, producto_id: p.id, producto: p.nombre, categoria: categorias.find((c) => c.id === p.categoria_id).nombre, talla: v.talla, color: v.color, stock: v.stock, stock_minimo: v.stock_minimo, stock_bajo: v.stock <= v.stock_minimo, producto_activo: p.activo }
  }
  function responderAsistente(pregunta) {
    const t = sinAcentos(pregunta)
    if (/stock bajo|stock minimo|poco stock/.test(t)) {
      const items = variantes.filter((v) => v.stock <= v.stock_minimo).sort((a, b) => a.sku.localeCompare(b.sku)).map(itemMcp)
      return { respuesta: `Hay ${items.length} variantes con el stock en el mínimo o por debajo: ${items.map((i) => i.sku).join(' y ')}.`, herramientas_usadas: [{ nombre: 'stock_bajo', argumentos: {}, resultado: { total: items.length, mostrados: items.length, truncado: false, items } }] }
    }
    if (/mas vendid|tallas|vendieron/.test(t)) {
      const jeans = t.includes('jean')
      const porTalla = t.includes('talla')
      const argumentos = { ...(jeans ? { categoria: 'Jeans' } : {}), ...MES, agrupar_por: porTalla ? 'talla' : 'producto' }
      const { cuerpo } = masVendidos({ ...MES, agrupar_por: argumentos.agrupar_por, categoria_id: jeans ? String(cat('Jeans').id) : undefined })
      const [primero, segundo] = cuerpo.items
      const texto = primero ? `Este mes ${porTalla ? 'la talla' : 'el producto'} ${primero.clave} fue ${porTalla ? 'la más vendida' : 'el más vendido'} (${primero.unidades} unidades)${segundo ? `, seguido de ${segundo.clave} (${segundo.unidades}).` : '.'}` : 'No hubo ventas netas este mes.'
      return { respuesta: texto, herramientas_usadas: [{ nombre: 'mas_vendidos', argumentos, resultado: cuerpo }] }
    }
    if (/vendimos|ventas|devoluciones|cuanto vend/.test(t)) {
      const reporte = ventasPorDia(MES.desde, MES.hasta)
      const conMovimiento = reporte.dias.filter((d) => d.num_ventas > 0 || d.ventas_total !== '0.00' || d.devoluciones_total !== '0.00')
      return {
        respuesta: `Este mes se vendió B/. ${reporte.totales.ventas_total} en ${reporte.totales.num_ventas} ventas y se devolvió B/. ${reporte.totales.devoluciones_total}; el neto es B/. ${reporte.totales.neto}.`,
        herramientas_usadas: [{ nombre: 'ventas_por_periodo', argumentos: MES, resultado: { ...reporte, dias: conMovimiento, dias_sin_movimiento: reporte.dias.length - conMovimiento.length } }],
      }
    }
    if (/inventario|vale|valor/.test(t)) {
      const r = valorInventario()
      return { respuesta: `El inventario vale B/. ${r.valor_costo} a precio de costo y B/. ${r.valor_venta} a precio de venta (${r.unidades} unidades en ${r.variantes} variantes).`, herramientas_usadas: [{ nombre: 'valor_inventario', argumentos: {}, resultado: r }] }
    }
    if (/stock|unidades|cuantas|hay /.test(t)) {
      const producto = productos.find((p) => t.includes(sinAcentos(p.nombre).split(' ')[0]))
      const elegidas = variantes.filter((v) => !producto || v.producto_id === producto.id)
      const items = elegidas.sort((a, b) => a.sku.localeCompare(b.sku)).map(itemMcp)
      return {
        respuesta: `Encontré ${items.length} variantes${producto ? ` de ${producto.nombre}` : ''} con ${items.reduce((s, i) => s + i.stock, 0)} unidades en total.`,
        herramientas_usadas: [{ nombre: 'consultar_stock', argumentos: producto ? { producto: producto.nombre.split(' ')[0].toLowerCase() } : {}, resultado: { total: items.length, mostrados: items.length, truncado: false, items } }],
      }
    }
    return { respuesta: 'No encontré datos de la tienda para responder esa pregunta. Prueba preguntando por stock, ventas, más vendidos o el valor del inventario.', herramientas_usadas: [] }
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
    ['PATCH', /^\/auth\/yo$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      if ((cuerpo.email || cuerpo.password_nueva) && cuerpo.password_actual !== USUARIOS['admin@percha.test'].password) return invalido('password_actual', 'La contraseña actual no es correcta.')
      if (vendedores.some((v) => v.email === cuerpo.email?.toLowerCase())) return error(409, 'EMAIL_DUPLICADO', 'Ya existe un usuario con ese correo.', { campo: 'email' })
      for (const campo of ['nombre', 'email']) if (campo in cuerpo) perfilAdmin[campo] = cuerpo[campo].trim()
      return { estado: 200, cuerpo: { ...usuario, ...perfilAdmin } }
    }],

    ['GET', /^\/vendedores$/, ({ usuario, consulta }) => soloAdmin(usuario) ?? { estado: 200, cuerpo: paginar(vendedores.filter((v) => !consulta.activo || String(v.activo) === consulta.activo).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')), consulta) }],
    ['POST', /^\/vendedores$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const email = cuerpo.email.trim().toLowerCase()
      if (email in USUARIOS || vendedores.some((v) => v.email === email)) return error(409, 'EMAIL_DUPLICADO', 'Ya existe un usuario con ese correo.', { campo: 'email' })
      const nuevo = { id: Math.max(...vendedores.map((v) => v.id)) + 1, nombre: cuerpo.nombre.trim(), email, activo: true, creado_en: ISO('2026-12-15') }
      vendedores.push(nuevo)
      return { estado: 201, cuerpo: nuevo }
    }],
    ['GET', /^\/vendedores\/(\d+)$/, ({ usuario, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const v = vendedores.find((x) => x.id === Number(params[0]))
      return v ? { estado: 200, cuerpo: v } : noEncontrado('vendedor', Number(params[0]))
    }],
    ['PATCH', /^\/vendedores\/(\d+)$/, ({ usuario, cuerpo, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const v = vendedores.find((x) => x.id === Number(params[0])); if (!v) return noEncontrado('vendedor', Number(params[0]))
      for (const campo of ['nombre', 'email', 'activo']) if (campo in cuerpo) v[campo] = cuerpo[campo]
      return { estado: 200, cuerpo: { ...v } }
    }],
    ['DELETE', /^\/vendedores\/(\d+)$/, ({ usuario, params }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const i = vendedores.findIndex((x) => x.id === Number(params[0])); if (i < 0) return noEncontrado('vendedor', Number(params[0]))
      if (vendedores[i].id === 2) return error(409, 'USUARIO_CON_HISTORIAL', 'Este vendedor ya registró operaciones y no se puede eliminar. Desactívalo.')
      vendedores.splice(i, 1)
      return { estado: 204, cuerpo: null }
    }],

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

    ['GET', /^\/reportes\/ventas-por-dia$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const falla = validarRango(consulta); if (falla) return falla
      return { estado: 200, cuerpo: ventasPorDia(consulta.desde, consulta.hasta) }
    }],
    ['GET', /^\/reportes\/mas-vendidos$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const r = masVendidos(consulta)
      return r.falla ?? { estado: 200, cuerpo: r.cuerpo }
    }],
    ['GET', /^\/reportes\/ganancia$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const r = ganancia(consulta)
      return r.falla ?? { estado: 200, cuerpo: r.cuerpo }
    }],
    ['GET', /^\/reportes\/valor-inventario$/, ({ usuario }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      return { estado: 200, cuerpo: valorInventario() }
    }],
    ['GET', /^\/alertas-stock$/, ({ usuario, consulta }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const estado = consulta.estado ?? 'abiertas'
      if (!['abiertas', 'todas'].includes(estado)) return invalido('estado', 'Debe ser abiertas o todas.')
      const lista = alertas.filter((a) => estado === 'todas' || a.repuesta_en === null).sort((a, b) => (a.emitida_en < b.emitida_en ? 1 : a.emitida_en > b.emitida_en ? -1 : b.id - a.id))
      const pagina = paginar(lista, consulta)
      return { estado: 200, cuerpo: { ...pagina, items: pagina.items.map(salidaAlerta) } }
    }],
    ['POST', /^\/asistente\/consultas$/, ({ usuario, cuerpo }) => {
      const prohibido = soloAdmin(usuario); if (prohibido) return prohibido
      const extra = soloClaves(cuerpo ?? {}, ['pregunta']); if (extra) return invalido(extra, 'Campo no permitido.')
      const falla = validarTexto(cuerpo?.pregunta, 'pregunta', 1000); if (falla) return falla
      return { estado: 200, cuerpo: responderAsistente(cuerpo.pregunta.trim()) }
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
    datos: { categorias, productos, variantes, proveedores, compras, movimientos, promociones, ventas, devoluciones, alertas },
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
