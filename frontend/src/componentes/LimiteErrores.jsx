import { Component } from 'react'
import { Aviso } from './Aviso.jsx'

// Si una pantalla falla al dibujarse, se avisa con un mensaje claro en vez de dejar la página en blanco.
export default class LimiteErrores extends Component {
  state = { fallo: false }

  static getDerivedStateFromError() {
    return { fallo: true }
  }

  componentDidCatch(error) {
    console.error('Fallo al dibujar la pantalla:', error)
  }

  render() {
    if (!this.state.fallo) return this.props.children
    return (
      <div className="contenido">
        <Aviso
          tipo="error"
          titulo="Algo salió mal en esta pantalla"
          acciones={
            <button className="btn" type="button" onClick={() => window.location.reload()}>
              Recargar la página
            </button>
          }
        >
          No se perdió nada de lo ya guardado. Recarga la página para volver a intentarlo.
        </Aviso>
      </div>
    )
  }
}
