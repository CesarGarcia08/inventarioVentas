// Dibujos decorativos de las prendas del catálogo. Se eligen por el nombre de la categoría y se tiñen con el
// color de la variante. Son solo ilustración: no llevan estampados ni textos porque no describen el producto real.

const quitarAcentos = (texto) => String(texto ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

// Palabras de la categoría -> tipo de prenda. El orden importa (lo primero que coincide gana).
const TIPOS = [
  ['zapatos', ['zapat', 'calzado', 'tenis', 'bota', 'sandalia']],
  ['hoodie', ['hoodie', 'sudadera', 'sueter', 'buzo', 'cardigan', 'saco']],
  ['chaqueta', ['chaqueta', 'abrigo', 'chamarra', 'chaleco', 'impermeable']],
  ['pantalon', ['pantalon', 'jean', 'vaquero', 'short', 'bermuda', 'leggin']],
  ['vestido', ['vestido', 'enterizo']],
  ['falda', ['falda']],
  ['blusa', ['blusa', 'camisa', 'top']],
  ['camiseta', ['camiseta', 'playera', 'polo', 'franela']],
]

// Accesorios: solo se reconocen por el nombre, cuando la categoría no dice qué prenda es.
const ACCESORIOS = [
  ['gorra', ['gorra']],
  ['sombrero', ['sombrero']],
  ['cinturon', ['cinturon', 'correa']],
  ['cartera', ['cartera', 'bolso']],
]

const buscarTipo = (lista, texto) => lista.find(([, palabras]) => palabras.some((p) => texto.includes(p)))?.[0]

// Manda la categoría; si no alcanza (por ejemplo «Accesorios»), se mira el nombre del producto.
export function tipoDePrenda(categoria, nombre) {
  const porNombre = quitarAcentos(nombre)
  return buscarTipo(TIPOS, quitarAcentos(categoria)) ?? buscarTipo(ACCESORIOS, porNombre) ?? buscarTipo(TIPOS, porNombre) ?? 'generica'
}

export const NEUTRO = '#a9b4cb'
// Azul mezclilla (el de la marca) para cuando no se conoce el color: producto sin variantes, o colores que no cargaron.
export const AZUL_MEZCLILLA = '#3b5b8f'
const COLORES = [
  ['mezclilla', '#4a6fa5'], ['marino', '#1f2f5c'], ['celeste', '#8fbbe0'], ['turquesa', '#2fa7a0'], ['azul', '#3f69b5'],
  ['negro', '#262a33'], ['blanco', '#fbfaf6'], ['crema', '#efe5cf'], ['beige', '#d9c29b'], ['gris', '#8d949f'], ['plata', '#c3c9d2'],
  ['vino', '#7a2438'], ['rojo', '#c23b3b'], ['rosa', '#e39aa8'], ['fucsia', '#c8348a'], ['morado', '#6b4a9a'], ['lila', '#b79bd6'],
  ['naranja', '#e4772e'], ['mostaza', '#d9a23a'], ['amarillo', '#f0cc3c'], ['verde', '#4c7a5b'], ['oliva', '#7b7a46'],
  ['marron', '#7b4b2d'], ['cafe', '#7b4b2d'], ['chocolate', '#5a3622'], ['dorado', '#c9a13b'], ['natural', '#e0c68f'],
]

// Devuelve el tono del nombre de un color. Si no lo conoce, un tono neutro (el nombre siempre se muestra en texto).
export function colorDe(nombre) {
  const texto = quitarAcentos(nombre)
  for (const [palabra, hex] of COLORES) if (texto.includes(palabra)) return { hex, conocido: true }
  return { hex: NEUTRO, conocido: false }
}

// Luminosidad aproximada (0 a 1) para decidir si las costuras van claras u oscuras.
export function esOscuro(hex) {
  const n = parseInt(hex.slice(1), 16)
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255]
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255 < 0.45
}

// Dibujos en un cuadro de 64 x 64. `cuerpo` se tiñe; `lineas` son costuras; `sombras` oscurecen detalles; `hilos` son pespuntes.
export const DIBUJOS = {
  camiseta: {
    cuerpo: 'M22 9 7 17l6 13 7-3v29h24V27l7 3 6-13-15-8c-2 6-18 6-20 0Z',
    sombras: ['M22 9c2 6 18 6 20 0l-3-1c-4 4-10 4-14 0Z'],
    hilos: ['M20 55h24'],
  },
  hoodie: {
    cuerpo: 'M23 8 8 16 4 49l9 2 5-18v25h28V33l5 18 9-2-4-33-15-8c-2 5-5 8-9 8s-7-3-9-8Z',
    sombras: ['M23 8c2 7 5 11 9 11s7-4 9-11l-3-1c-2 4-4 6-6 6s-4-2-6-6Z'],
    lineas: ['M24 42h16l3 10H21Z', 'M29 19v9M35 19v9'],
    hilos: ['M19 56h26'],
  },
  chaqueta: {
    cuerpo: 'M24 9 10 17 6 51h9l3-22v28h28V29l3 22h9l-4-34-14-8-8 10Z',
    sombras: ['M24 9l8 10 8-10-3-1-5 6-5-6Z'],
    lineas: ['M32 19v38', 'M22 42h6M36 42h6'],
    hilos: ['M19 33v22M45 33v22'],
  },
  pantalon: {
    cuerpo: 'M18 9h28l5 48H36l-4-30-4 30H13Z',
    sombras: ['M18 9h28v6H18Z'],
    lineas: ['M32 15v12'],
    hilos: ['M20 20l-3 34M44 20l3 34'],
  },
  vestido: {
    cuerpo: 'M24 9l-2 11 4 9-13 28h38L38 29l4-9-2-11c-2 8-14 8-16 0Z',
    sombras: ['M24 9c2 8 14 8 16 0l-3-1c-3 4-7 4-10 0Z'],
    lineas: ['M26 29h12'],
    hilos: ['M16 55h32'],
  },
  falda: {
    cuerpo: 'M22 9h20l11 44H11Z',
    sombras: ['M22 9h20v6H22Z'],
    lineas: ['M27 15l-5 38M37 15l5 38M32 15v38'],
    hilos: ['M13 49h38'],
  },
  blusa: {
    cuerpo: 'M24 9 10 19 7 41h9l3-11-2 27h30l-2-27 3 11h9l-3-22-14-10-8 12Z',
    sombras: ['M24 9l8 12 8-12-3-1-5 6-5-6Z'],
    lineas: ['M32 21v36'],
    hilos: ['M19 55h26'],
  },
  zapatos: {
    cuerpo: 'M5 38c0-9 5-15 13-15l7 7c4 3 10 5 17 7 9 2 17 5 17 12v3H5Z',
    sombras: ['M5 46h54v4H5Z'],
    lineas: ['M22 32l5 3M26 28l5 3M31 26l5 3'],
    hilos: ['M8 52h48'],
  },
  // `suelto`: no va en una percha, cuelga del gancho a esa altura.
  gorra: {
    suelto: 14,
    cuerpo: 'M9 37c-1-14 8-23 21-23s21 8 22 20c6 2 10 5 10 9-7 4-18 2-27-1-9-2-18-2-26-5Z',
    sombras: ['M52 34c6 2 10 5 10 9-7 4-18 2-27-1 8-1 13-3 17-8Z'],
    lineas: ['M30 14c-5 6-8 13-8 23', 'M30 14c6 5 9 12 9 22'],
    hilos: ['M11 34c8 2 15 3 22 5'],
  },
  sombrero: {
    suelto: 13,
    cuerpo: 'M3 42c0-4 9-7 14-8 1-13 5-21 15-21s14 8 15 21c5 1 14 4 14 8 0 8-58 8-58 0Z',
    sombras: ['M17 34c4 3 26 3 30 0l-.6-6c-5 3-24 3-28.8 0Z'],
    lineas: ['M8 43c10 4 38 4 48 0'],
  },
  cinturon: {
    suelto: 9,
    cuerpo: 'M20 9h9v37c0 4 6 4 6 0V14h9v33c0 14-24 14-24 0Z',
    lineas: ['M39.5 40v.1M39.5 34v.1M39.5 28v.1'],
    hilos: ['M22.5 18v28'],
    hebilla: 'M17.5 8h14v9h-14ZM24.5 8v9',
  },
  cartera: {
    suelto: 13,
    cuerpo: 'M8 28h11c0-21 26-21 26 0h11l4 25c-10 4-46 4-56 0ZM23 28h18c0-15-18-15-18 0Z',
    sombras: ['M8 28h48l-3 9c-8 8-34 8-42 0Z'],
    lineas: ['M11 37c8 8 34 8 42 0'],
    hilos: ['M8 50c10 3 38 3 48 0'],
  },
  generica: {
    cuerpo: 'M10 22c8-4 36-4 44 0v22c-8 4-36 4-44 0Z',
    sombras: ['M10 22c8-4 36-4 44 0v5c-8-4-36-4-44 0Z'],
    lineas: ['M10 34c8 3 36 3 44 0'],
    hilos: ['M14 40c8 2 28 2 36 0'],
  },
}

// Orden habitual de tallas: primero las de letras, luego las numéricas, luego el resto.
const LETRAS = ['xxs', 'xs', 's', 'm', 'l', 'xl', 'xxl', 'xxxl', 'unica', 'u']
export function compararTallas(a, b) {
  const x = quitarAcentos(a)
  const y = quitarAcentos(b)
  const nx = Number(x)
  const ny = Number(y)
  if (!Number.isNaN(nx) && !Number.isNaN(ny)) return nx - ny
  if (!Number.isNaN(nx)) return -1
  if (!Number.isNaN(ny)) return 1
  const ix = LETRAS.indexOf(x)
  const iy = LETRAS.indexOf(y)
  if (ix >= 0 && iy >= 0) return ix - iy
  if (ix >= 0) return -1
  if (iy >= 0) return 1
  return x.localeCompare(y, 'es')
}
