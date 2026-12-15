import { Navigate, Route, Routes } from 'react-router-dom'
import LimiteErrores from './componentes/LimiteErrores.jsx'
import Layout from './componentes/Layout.jsx'
import RutaProtegida from './componentes/RutaProtegida.jsx'
import AjusteInventario from './paginas/AjusteInventario.jsx'
import Categorias from './paginas/Categorias.jsx'
import CompraDetalle from './paginas/CompraDetalle.jsx'
import CompraNueva from './paginas/CompraNueva.jsx'
import Compras from './paginas/Compras.jsx'
import IniciarSesion from './paginas/IniciarSesion.jsx'
import Movimientos from './paginas/Movimientos.jsx'
import NoEncontrada from './paginas/NoEncontrada.jsx'
import ProductoDetalle from './paginas/ProductoDetalle.jsx'
import ProductoFormulario from './paginas/ProductoFormulario.jsx'
import Productos from './paginas/Productos.jsx'
import ProveedorFormulario from './paginas/ProveedorFormulario.jsx'
import Proveedores from './paginas/Proveedores.jsx'
import VarianteFormulario from './paginas/VarianteFormulario.jsx'
import { ProveedorSesion } from './sesion/SesionContext.jsx'

export default function App() {
  return (
    <ProveedorSesion>
      <LimiteErrores>
      <Routes>
        <Route path="/iniciar-sesion" element={<IniciarSesion />} />
        <Route element={<RutaProtegida />}>
          <Route element={<Layout />}>
            <Route index element={<Navigate to="/productos" replace />} />
            <Route path="/productos" element={<Productos />} />
            <Route path="/productos/:id" element={<ProductoDetalle />} />
            <Route element={<RutaProtegida soloAdministrador />}>
              <Route path="/productos/nuevo" element={<ProductoFormulario />} />
              <Route path="/productos/:id/editar" element={<ProductoFormulario />} />
              <Route path="/productos/:id/variantes/nueva" element={<VarianteFormulario />} />
              <Route path="/variantes/:id/editar" element={<VarianteFormulario />} />
              <Route path="/categorias" element={<Categorias />} />
              <Route path="/proveedores" element={<Proveedores />} />
              <Route path="/proveedores/nuevo" element={<ProveedorFormulario />} />
              <Route path="/proveedores/:id/editar" element={<ProveedorFormulario />} />
              <Route path="/compras" element={<Compras />} />
              <Route path="/compras/nueva" element={<CompraNueva />} />
              <Route path="/compras/:id" element={<CompraDetalle />} />
              <Route path="/inventario/ajustes" element={<AjusteInventario />} />
              <Route path="/inventario/movimientos" element={<Movimientos />} />
            </Route>
            <Route path="*" element={<NoEncontrada />} />
          </Route>
        </Route>
      </Routes>
      </LimiteErrores>
    </ProveedorSesion>
  )
}
