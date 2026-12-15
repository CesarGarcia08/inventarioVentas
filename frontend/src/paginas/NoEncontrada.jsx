import { useTitulo } from '../utilidades/hooks.js'
import { Link } from 'react-router-dom'
import { EstadoVacio } from '../componentes/Estados.jsx'

export default function NoEncontrada() {
  useTitulo('Página no encontrada')
  return (
    <section className="pantalla" aria-labelledby="t-no">
      <div className="cabecera">
        <h1 id="t-no">Página no encontrada</h1>
      </div>
      <EstadoVacio titulo="Esta dirección no existe" texto="Revisa la dirección o vuelve al catálogo.">
        <Link className="btn" to="/productos">
          Ir a productos
        </Link>
      </EstadoVacio>
    </section>
  )
}
