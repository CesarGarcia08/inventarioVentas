import { Route, Routes } from 'react-router-dom'
import LimiteErrores from './componentes/LimiteErrores.jsx'
import Layout from './componentes/Layout.jsx'
import RutaProtegida from './componentes/RutaProtegida.jsx'
import Alertas from './paginas/Alertas.jsx'
import Asistente from './paginas/Asistente.jsx'
import AjusteInventario from './paginas/AjusteInventario.jsx'
import Categorias from './paginas/Categorias.jsx'
import CompraDetalle from './paginas/CompraDetalle.jsx'
import CompraNueva from './paginas/CompraNueva.jsx'
import Compras from './paginas/Compras.jsx'
import DevolucionDetalle from './paginas/DevolucionDetalle.jsx'
import DevolucionNueva from './paginas/DevolucionNueva.jsx'
import Devoluciones from './paginas/Devoluciones.jsx'
import IniciarSesion from './paginas/IniciarSesion.jsx'
import Inicio from './paginas/Inicio.jsx'
import Movimientos from './paginas/Movimientos.jsx'
import NoEncontrada from './paginas/NoEncontrada.jsx'
import Perfil from './paginas/Perfil.jsx'
import ProductoDetalle from './paginas/ProductoDetalle.jsx'
import ProductoFormulario from './paginas/ProductoFormulario.jsx'
import Productos from './paginas/Productos.jsx'
import ProveedorFormulario from './paginas/ProveedorFormulario.jsx'
import PromocionFormulario from './paginas/PromocionFormulario.jsx'
import Promociones from './paginas/Promociones.jsx'
import Proveedores from './paginas/Proveedores.jsx'
import Reportes from './paginas/Reportes.jsx'
import VendedorFormulario from './paginas/VendedorFormulario.jsx'
import Vendedores from './paginas/Vendedores.jsx'
import Vender from './paginas/Vender.jsx'
import VentaDetalle from './paginas/VentaDetalle.jsx'
import Ventas from './paginas/Ventas.jsx'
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
            <Route index element={<Inicio />} />
            <Route path="/productos" element={<Productos />} />
            <Route path="/productos/:id" element={<ProductoDetalle />} />
            <Route path="/ventas" element={<Ventas />} />
            <Route path="/ventas/nueva" element={<Vender />} />
            <Route path="/ventas/:id" element={<VentaDetalle />} />
            <Route path="/ventas/:id/devolver" element={<DevolucionNueva />} />
            <Route path="/devoluciones" element={<Devoluciones />} />
            <Route path="/devoluciones/:id" element={<DevolucionDetalle />} />
            <Route path="/promociones" element={<Promociones />} />
            <Route element={<RutaProtegida soloAdministrador />}>
              <Route path="/productos/nuevo" element={<ProductoFormulario />} />
              <Route path="/productos/:id/editar" element={<ProductoFormulario />} />
              <Route path="/productos/:id/variantes/nueva" element={<VarianteFormulario />} />
              <Route path="/variantes/:id/editar" element={<VarianteFormulario />} />
              <Route path="/categorias" element={<Categorias />} />
              <Route path="/promociones/nueva" element={<PromocionFormulario />} />
              <Route path="/promociones/:id/editar" element={<PromocionFormulario />} />
              <Route path="/proveedores" element={<Proveedores />} />
              <Route path="/proveedores/nuevo" element={<ProveedorFormulario />} />
              <Route path="/proveedores/:id/editar" element={<ProveedorFormulario />} />
              <Route path="/compras" element={<Compras />} />
              <Route path="/compras/nueva" element={<CompraNueva />} />
              <Route path="/compras/:id" element={<CompraDetalle />} />
              <Route path="/inventario/ajustes" element={<AjusteInventario />} />
              <Route path="/inventario/movimientos" element={<Movimientos />} />
              <Route path="/reportes" element={<Reportes />} />
              <Route path="/alertas" element={<Alertas />} />
              <Route path="/asistente" element={<Asistente />} />
              <Route path="/vendedores" element={<Vendedores />} />
              <Route path="/vendedores/nuevo" element={<VendedorFormulario />} />
              <Route path="/vendedores/:id/editar" element={<VendedorFormulario />} />
              <Route path="/perfil" element={<Perfil />} />
            </Route>
            <Route path="*" element={<NoEncontrada />} />
          </Route>
        </Route>
      </Routes>
      </LimiteErrores>
    </ProveedorSesion>
  )
}
