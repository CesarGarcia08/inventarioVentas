// Revisiones rápidas antes de enviar; el backend vuelve a validar todo.
export const LARGO_MINIMO_CLAVE = 8

export function revisarNombreYCorreo({ nombre, email }) {
  const faltan = {}
  if (!nombre.trim()) faltan.nombre = 'Escribe el nombre.'
  if (!/^[^\s@]+@[^\s@]+$/.test(email.trim())) faltan.email = 'Escribe un correo válido, por ejemplo ana@tienda.com.'
  return faltan
}

export function revisarClave(clave, repetida) {
  if (clave.length < LARGO_MINIMO_CLAVE) return { clave: `Usa al menos ${LARGO_MINIMO_CLAVE} caracteres.` }
  return clave === repetida ? {} : { repetida: 'Las contraseñas no coinciden.' }
}
