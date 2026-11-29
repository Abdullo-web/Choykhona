// Настройки Vite. В режиме разработки запросы /api передаются на backend (http://localhost:8000).
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // доступно с телефона в той же Wi-Fi
    port: 5173,
    proxy: {
      '/api': { target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000', ws: true }, // ws — для живых прав
    },
  },
})
