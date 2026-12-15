// Encabezado de cada pantalla: una pretina de mezclilla con el título, la ruta de navegación y las acciones.
// `migas`: ruta para volver; `nota`: texto corto a la derecha; `children`: enlaces o botones.
export default function Encabezado({ id, titulo, migas, nota, children }) {
  return (
    <div className="cabecera">
      <div>
        {migas && <p className="migas">{migas}</p>}
        <h1 id={id}>{titulo}</h1>
      </div>
      {nota && <p className="nota-cabecera">{nota}</p>}
      {children && <div className="acciones">{children}</div>}
    </div>
  )
}
