import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, Vite proxies API and WebSocket calls to Django so the app uses one origin, like production.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
})
