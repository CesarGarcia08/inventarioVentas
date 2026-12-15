import { useCallback, useEffect, useRef, useState } from 'react'
import { comoErrorApi } from './errores.js'

// Carga datos cuando cambia `clave`. `cargador` puede cambiar en cada render sin volver a pedir.
export function useCargar(cargador, clave) {
  const [intento, setIntento] = useState(0)
  const [resultado, setResultado] = useState({ clave: null, datos: null, error: null })
  const referencia = useRef(cargador)
  useEffect(() => {
    referencia.current = cargador
  })
  const claveActual = `${clave}#${intento}`

  useEffect(() => {
    let vigente = true
    referencia.current()
      .then((datos) => vigente && setResultado({ clave: claveActual, datos, error: null }))
      .catch((error) => vigente && setResultado({ clave: claveActual, datos: null, error: comoErrorApi(error) }))
    return () => {
      vigente = false
    }
  }, [claveActual])

  const cargando = resultado.clave !== claveActual
  return {
    cargando,
    datos: cargando ? null : resultado.datos,
    error: cargando ? null : resultado.error,
    recargar: useCallback(() => setIntento((n) => n + 1), []),
  }
}

// Evita los envíos dobles: mientras una acción está en curso, otra igual se ignora.
export function useEnvio() {
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState(null)
  const bloqueo = useRef(false)

  const enviar = useCallback(async (accion) => {
    if (bloqueo.current) return undefined
    bloqueo.current = true
    setEnviando(true)
    setError(null)
    try {
      return await accion()
    } catch (fallo) {
      setError(comoErrorApi(fallo))
      return undefined
    } finally {
      bloqueo.current = false
      setEnviando(false)
    }
  }, [])

  return { enviando, error, enviar, limpiar: useCallback(() => setError(null), []) }
}

export const TOPE_LISTAS = 1000

// Carga las páginas de un listado paginado (para llenar listas desplegables), hasta TOPE_LISTAS elementos.
// `incompleta` es true si la API tiene más de los que se cargaron.
export async function cargarTodas(listar, parametros = {}, maximoPaginas = TOPE_LISTAS / 100) {
  const items = []
  let total = 0
  for (let pagina = 1; pagina <= maximoPaginas; pagina += 1) {
    const respuesta = await listar({ ...parametros, pagina, tamano: 100 })
    items.push(...respuesta.items)
    total = respuesta.total
    if (items.length >= total || respuesta.items.length === 0) break
  }
  return { items, incompleta: items.length < total, total }
}

// Cuando aparece un error nuevo, el foco va al primer campo marcado como inválido dentro del formulario.
// (Un lector de pantalla lee entonces la etiqueta y el error asociado al campo.)
export function useEnfocarError(ref, errorLocal, errorApi) {
  useEffect(() => {
    if (!errorLocal && !errorApi) return
    ref.current?.querySelector('[aria-invalid="true"]')?.focus()
  }, [ref, errorLocal, errorApi])
}

export function nombreVariante(v) {
  return `${v.producto.nombre}, ${v.talla} ${v.color} (${v.sku})`
}

// Número de página de la URL (?pagina=). Cualquier valor que no sea un entero de 1 a 1 000 000 cuenta como la página 1.
export function leerPagina(parametros) {
  const n = Number(parametros.get('pagina'))
  return Number.isInteger(n) && n >= 1 && n <= 1_000_000 ? n : 1
}

// La clave que reinicia un formulario de filtros: cambia con los filtros, no con la página.
export function claveDeFiltros(parametros) {
  const sin = new URLSearchParams(parametros)
  sin.delete('pagina')
  return sin.toString()
}

// Título de la pestaña del navegador para cada pantalla.
export function useTitulo(texto) {
  useEffect(() => {
    document.title = texto ? `${texto} · Percha` : 'Percha'
  }, [texto])
}
