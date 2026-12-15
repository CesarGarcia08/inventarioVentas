import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useSesion } from '../sesion/SesionContext.jsx'
import Marca from './Marca.jsx'

function PantallaCarga({ texto }) {
  return (
    <div className="pantalla-carga">
      <div className="carga-sesion" role="status">
        <div className="marca">
          <Marca />
          Percha
        </div>
        <span className="indicador" aria-hidden="true" />
        <p>{texto}</p>
      </div>
    </div>
  )
}

// Exige sesión. Con `soloAdministrador`, el vendedor vuelve a Productos con un aviso
// (el backend responde 403 de todos modos: esto solo evita mostrarle pantallas que no puede usar).
export default function RutaProtegida({ soloAdministrador = false }) {
  const { estado, esAdministrador } = useSesion()
  const ubicacion = useLocation()

  if (estado === 'verificando') {
    return <PantallaCarga texto="Comprobando tu sesión…" />
  }
  if (estado === 'anonima') {
    return <Navigate to="/iniciar-sesion" replace state={{ desde: ubicacion.pathname + ubicacion.search }} />
  }
  if (soloAdministrador && !esAdministrador) {
    return (
      <Navigate
        to="/productos"
        replace
        state={{ aviso: 'Esa sección es solo para administradores. Tu rol no tiene acceso.' }}
      />
    )
  }
  return <Outlet />
}
