import { defineConfig, devices } from '@playwright/test'

// Los puertos se pueden cambiar con PERCHA_PUERTO_WEB y PERCHA_PUERTO_API si los de siempre están ocupados.
const puertoWeb = process.env.PERCHA_PUERTO_WEB ?? '5173'
const puertoApi = process.env.PERCHA_PUERTO_API ?? '8000'

// Pruebas en un navegador real. Playwright levanta el backend y Vite, o reutiliza los que ya
// estén en marcha. Usa el Chrome instalado: no hace falta descargar otro navegador.
export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  workers: 1,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: `http://localhost:${puertoWeb}`,
    locale: 'es-PA',
    timezoneId: 'America/Panama',
    screenshot: 'on',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'escritorio', use: { ...devices['Desktop Chrome'], channel: 'chrome' } },
    { name: 'celular', use: { ...devices['Pixel 7'], channel: 'chrome' } },
  ],
  webServer: [
    {
      command: `uv run python -m uvicorn app.main:app --port ${puertoApi}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${puertoApi}/docs`,
      reuseExistingServer: true,
    },
    {
      command: `npm run dev -- --strictPort --port ${puertoWeb}`,
      url: `http://localhost:${puertoWeb}`,
      env: { PERCHA_PUERTO_API: puertoApi },
      reuseExistingServer: true,
    },
  ],
})
