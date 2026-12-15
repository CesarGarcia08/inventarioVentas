import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// Sin "globals" de Vitest, Testing Library no limpia el DOM solo.
afterEach(cleanup)

// jsdom no implementa scrollTo y la interfaz lo usa al cambiar de pantalla.
window.scrollTo = () => {}

// jsdom tampoco dibuja en un lienzo: sin contexto, el perchero del inicio de sesión no se anima y el formulario sigue igual.
HTMLCanvasElement.prototype.getContext = () => null

// Con la máquina cargada (por ejemplo corriendo Playwright a la vez) 1 s por defecto no alcanza.
configure({ asyncUtilTimeout: 8000 })
