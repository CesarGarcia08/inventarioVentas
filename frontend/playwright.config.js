import { defineConfig, devices } from '@playwright/test'

// Pruebas en un navegador real. Playwright levanta el backend y Vite, o reutiliza los que ya
// estén en marcha. Usa el Chrome instalado: no hace falta descargar otro navegador.
export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  workers: 1,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: 'http://localhost:5173',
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
      command: 'uv run python -m uvicorn app.main:app --port 8000',
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/docs',
      reuseExistingServer: true,
    },
    {
      command: 'npm run dev -- --strictPort',
      url: 'http://localhost:5173',
      reuseExistingServer: true,
    },
  ],
})
