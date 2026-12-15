import { useEffect, useImperativeHandle, useRef } from 'react'
import { ANCHO, crearImagenes, ORDEN, P } from './prendasPerchero.js'
import Marca from './Marca.jsx'

// Copia de una prenda para la fila de atrás: más suave y oscura. Se prepara una vez; después solo se mueve la imagen.
function alFondo({ gancho, img }, nombre) {
  const lienzo = document.createElement('canvas')
  lienzo.width = 270
  lienzo.height = 360
  const g = lienzo.getContext('2d')
  g.filter = 'blur(1.6px)'
  if (!P[nombre].libre) g.drawImage(gancho, 0, 0, 270, 360)
  g.drawImage(img[nombre], 0, 0, 270, 360)
  g.filter = 'none'
  g.globalCompositeOperation = 'source-atop'
  g.fillStyle = '#213463c4'
  g.fillRect(0, 0, 270, 360)
  return lienzo
}

// Pantalla de acceso: un perchero con ropa que se desliza y reacciona al mouse (adaptado de
// propuesta-diseno/acceso-vivo.html). Es solo decoración: el formulario (`children`) funciona aunque el
// lienzo no exista o falle. Se pausa con la pestaña oculta y queda quieto con "reducir movimiento".
//   ref.impulsar(): da un empujón al perchero (se usa al enviar el formulario).
//   cargarImagenes: se puede cambiar en pruebas.
export default function Perchero({ children, ref, cargarImagenes = crearImagenes }) {
  const cajaRef = useRef(null)
  const lienzoRef = useRef(null)
  const hebraRef = useRef(null)
  const impulso = useRef(null)

  useImperativeHandle(ref, () => ({ impulsar: () => impulso.current?.() }), [])

  // La hebra sale del lema y llega, con su aguja, a la etiqueta del formulario. Se mide porque depende del ancho.
  useEffect(() => {
    function tender() {
      const svg = hebraRef.current
      const colgante = svg?.closest('.acceso').querySelector('.colgante')
      const texto = svg?.parentElement.querySelector('.lema-texto')
      const r = svg?.getBoundingClientRect()
      if (!colgante || !texto || !r.width) return // sin medidas (o en celular) no hay hebra
      const fin = texto.getBoundingClientRect()
      const x1 = fin.right - r.left + 18
      const y1 = fin.top + fin.height / 2 - r.top + 2
      const x2 = colgante.offsetLeft - 64 // offsetLeft no cambia mientras la etiqueta se balancea
      // en pantallas muy altas la etiqueta queda más arriba que el lema: la aguja sube hasta ella
      const y2 = Math.min(y1 - 58, colgante.offsetTop + colgante.offsetHeight - r.top - window.scrollY - 60)
      svg.querySelector('path').setAttribute('d', `M${x1} ${y1}C${x1 + 130} ${y1 + 34} ${x2 - 150} ${y1 + 26} ${x2 - 70} ${y2 + 30}S${x2 - 20} ${y2 + 6} ${x2} ${y2}`)
      svg.querySelector('g').setAttribute('transform', `translate(${x2 + 44} ${y2 - 12}) rotate(165)`)
    }
    tender()
    document.fonts?.ready?.then(tender)
    window.addEventListener('resize', tender)
    return () => window.removeEventListener('resize', tender)
  }, [])

  useEffect(() => {
    const caja = cajaRef.current
    const lienzo = lienzoRef.current
    let g = null
    try {
      g = lienzo?.getContext?.('2d') ?? null
    } catch {
      g = null
    }
    if (!g || !caja) return undefined // sin lienzo: solo queda el fondo y el formulario

    const reducir = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    let quieto = Boolean(reducir?.matches)
    let vivo = true
    let cuadroPedido = 0
    let ultimo = 0
    let vel = quieto ? 0 : -150
    let raton = null
    let W = 0
    let H = 0
    let E = 1
    let D = 1
    let y0 = 118
    let largo = 0
    let items = []
    let imagenes = null
    let fondo = null // las mismas prendas, suaves y oscuras, para la fila de atrás
    let corrida = 0

    function pintarFondo() {
      if (!fondo || W <= 800) return
      const escala = E * 0.6
      const y = y0 + 34 * E
      const paso = 172 * escala
      g.fillStyle = '#7d5f22'
      g.fillRect(0, y - 3, W, 5)
      for (let i = 0; i < Math.ceil(W / paso) + 3; i++) {
        const k = Math.floor(corrida / paso) + i
        const x = i * paso - (corrida % paso) - paso * 0.5
        g.drawImage(fondo[(k * 3) % ORDEN.length], x - 130 * escala, y - 12 * escala, 270 * escala, 360 * escala)
      }
    }

    function pintar() {
      if (!imagenes) return
      g.setTransform(D, 0, 0, D, 0, 0)
      g.clearRect(0, 0, W, H)
      pintarFondo()
      g.fillStyle = '#0a102644'
      g.fillRect(0, y0 + 14, W, 9)
      for (const o of items) {
        if (o.x < -150 * E || o.x > W + 150 * E) continue
        g.save()
        g.translate(o.x, y0)
        g.rotate((o.a * Math.PI) / 180)
        g.scale(E, E)
        g.translate(-120, -2)
        if (!P[o.n].libre) g.drawImage(imagenes.gancho, -10, -10, 270, 360)
        g.translate(120, 60)
        g.transform(1, 0, Math.tan((-o.b * Math.PI) / 180), 1, 0, 0)
        g.translate(-120, -60)
        g.drawImage(imagenes.img[o.n], -10, -10, 270, 360)
        g.restore()
      }
      const m = g.createLinearGradient(0, y0 - 5, 0, y0 + 6)
      m.addColorStop(0, '#ffe09a')
      m.addColorStop(0.4, '#f2b632')
      m.addColorStop(1, '#a86f0c')
      g.fillStyle = m
      g.fillRect(0, y0 - 5, W, 11)
    }

    // Cada prenda ocupa su propio ancho: quedan juntas, rozándose, como en una tienda.
    function armar() {
      const r = caja.getBoundingClientRect()
      W = r.width
      H = r.height
      D = Math.min(1.5, window.devicePixelRatio || 1)
      const cel = window.innerWidth <= 800
      E = cel ? 0.58 : Math.min(1.3, H / 640)
      const paso = 196 * E
      y0 = cel ? 70 : 118
      H = Math.min(H, y0 + 360 * E)
      lienzo.style.height = `${H}px`
      lienzo.width = W * D
      lienzo.height = H * D
      let x = -40 * E
      const total = Math.ceil((Math.ceil(W / (paso * 0.72)) + 4) / ORDEN.length) * ORDEN.length
      items = Array.from({ length: total }, (_, i) => {
        const n = ORDEN[i % ORDEN.length]
        const aqui = x
        x += (((ANCHO[n] + ANCHO[ORDEN[(i + 1) % ORDEN.length]]) / 2) * 0.9) * E
        return { n, x: aqui, a: quieto ? 0 : 9, v: 0, b: 0, w: 0, f: i * 1.7, k: 30 + ((i * 7) % 5) * 2.4 }
      })
      largo = x + 40 * E
      pintar()
    }

    // Cada prenda es un péndulo amortiguado; la tela sigue al gancho con retraso.
    function cuadro(t) {
      cuadroPedido = 0
      if (!vivo || quieto || document.hidden) return
      const dt = Math.min(0.033, (t - ultimo) / 1000 || 0.016)
      ultimo = t
      const antes = vel
      vel += (-16 - vel) * dt * 1.5
      const ac = (vel - antes) / dt
      corrida -= vel * 0.45 * dt // la fila de atrás va más lenta
      for (const o of items) {
        o.x += vel * dt
        if (o.x < -170 * E) o.x += largo
        let f = -o.k * o.a - 2.1 * o.v + ac * 0.55 + Math.sin(t / 1500 + o.f) * 16
        if (raton) {
          const dx = raton.x - o.x
          const dy = raton.y - y0
          if (Math.abs(dx) < 95 * E && dy > 0 && dy < 320 * E) f -= raton.v * 0.5 * (1 - Math.abs(dx) / (95 * E))
        }
        o.v += f * dt
        o.a = Math.max(-24, Math.min(24, o.a + o.v * dt))
        o.w += ((o.a * 0.55 - o.b) * 46 - 5 * o.w) * dt
        o.b += o.w * dt
      }
      if (raton) raton.v *= 0.86
      pintar()
      cuadroPedido = requestAnimationFrame(cuadro)
    }

    const empezar = () => {
      if (!vivo || quieto || document.hidden || cuadroPedido || !imagenes) return
      ultimo = 0
      cuadroPedido = requestAnimationFrame(cuadro)
    }
    const parar = () => {
      if (cuadroPedido) cancelAnimationFrame(cuadroPedido)
      cuadroPedido = 0
    }

    const alMover = (e) => {
      const r = caja.getBoundingClientRect()
      const x = e.clientX - r.left
      raton = { x, y: e.clientY - r.top, v: raton ? Math.max(-900, Math.min(900, raton.v + (x - raton.x) * 14)) : 0 }
    }
    const alSalir = () => {
      raton = null
    }
    const alVer = () => (document.hidden ? parar() : empezar())
    const alCambiarMovimiento = () => {
      quieto = Boolean(reducir?.matches)
      if (quieto) {
        parar()
        vel = 0
        items.forEach((o) => Object.assign(o, { a: 0, v: 0, b: 0, w: 0 }))
        pintar()
      } else {
        vel = -150
        empezar()
      }
    }

    impulso.current = () => {
      if (!quieto) vel = -620
    }
    caja.addEventListener('pointermove', alMover)
    caja.addEventListener('pointerleave', alSalir)
    window.addEventListener('resize', armar)
    document.addEventListener('visibilitychange', alVer)
    reducir?.addEventListener?.('change', alCambiarMovimiento)

    cargarImagenes()
      .then((cargadas) => {
        if (!vivo) return
        fondo = ORDEN.map((n) => alFondo(cargadas, n))
        imagenes = cargadas
        armar()
        empezar()
      })
      .catch(() => {}) // si las prendas no se pueden dibujar, el acceso sigue funcionando sin ellas

    return () => {
      vivo = false
      parar()
      impulso.current = null
      caja.removeEventListener('pointermove', alMover)
      caja.removeEventListener('pointerleave', alSalir)
      window.removeEventListener('resize', armar)
      document.removeEventListener('visibilitychange', alVer)
      reducir?.removeEventListener?.('change', alCambiarMovimiento)
    }
  }, [cargarImagenes])

  return (
    <div className="acceso">
      <section className="tienda" ref={cajaRef}>
        <div className="luz" />
        <div className="marca t">
          <Marca />
          Percha
        </div>
        <canvas className="riel" ref={lienzoRef} aria-hidden="true" />
        <div className="piso" />
        <svg className="hebra" ref={hebraRef} aria-hidden="true">
          <path fill="none" stroke="#f2b632" strokeWidth="2.5" strokeDasharray="11 7" strokeLinecap="round" />
          <g>
            <path d="M0 0 46-3.2a3.2 3.2 0 0 1 0 6.4Z" fill="#e9eef8" />
            <path d="M37 0h8" stroke="#22345f" strokeWidth="1.8" strokeLinecap="round" />
          </g>
        </svg>
        <div className="lema">
          <p className="t lema-titulo">Cada prenda en su lugar.</p>
          <p>
            <span className="lema-texto">Inventario y ventas de la tienda.</span>
          </p>
        </div>
      </section>
      {children}
    </div>
  )
}
