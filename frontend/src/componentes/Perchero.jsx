import { useEffect, useImperativeHandle, useRef } from 'react'
import { ANCHO, crearImagenes, ORDEN, P } from './prendasPerchero.js'
import Marca from './Marca.jsx'

// Pantalla de acceso: un perchero con ropa que se desliza y reacciona al mouse (adaptado de
// propuesta-diseno/acceso-vivo.html). Es solo decoración: el formulario (`children`) funciona aunque el
// lienzo no exista o falle. Se pausa con la pestaña oculta y queda quieto con "reducir movimiento".
//   ref.impulsar(): da un empujón al perchero (se usa al enviar el formulario).
//   cargarImagenes: se puede cambiar en pruebas.
export default function Perchero({ children, ref, cargarImagenes = crearImagenes }) {
  const cajaRef = useRef(null)
  const lienzoRef = useRef(null)
  const impulso = useRef(null)

  useImperativeHandle(ref, () => ({ impulsar: () => impulso.current?.() }), [])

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

    function pintar() {
      if (!imagenes) return
      g.setTransform(D, 0, 0, D, 0, 0)
      g.clearRect(0, 0, W, H)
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
      E = cel ? 0.62 : Math.min(1.42, H / 610)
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
        x += (((ANCHO[n] + ANCHO[ORDEN[(i + 1) % ORDEN.length]]) / 2) * 0.86) * E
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
        <div className="lema">
          <p className="t lema-titulo">Cada prenda en su lugar.</p>
          <p>Inventario y ventas de la tienda.</p>
        </div>
      </section>
      {children}
    </div>
  )
}
