import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { defineConfig } from 'vite'

const api = process.env.DOCBRAIN_API || 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(__dirname, 'src') } },
  // /api for the app, /mcp and /oauth so MCP apps can also use the dev port
  server: { proxy: { '/api': api, '/mcp': api, '/oauth': api, '/.well-known': api } },
})
