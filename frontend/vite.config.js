import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// El navegador llama a /api en el mismo origen y Vite lo reenvía al backend,
// por eso el backend no necesita CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': `http://127.0.0.1:${process.env.PERCHA_PUERTO_API ?? '8000'}`,
    },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{js,jsx}'], // las de e2e/ las corre Playwright
    setupFiles: './src/setupTests.js',
    testTimeout: 20000,
  },
})
