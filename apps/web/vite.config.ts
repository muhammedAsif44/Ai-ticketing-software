import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    // Must come before react(): it builds src/routeTree.gen.ts from src/routes/.
    tanstackRouter({ target: 'react', autoCodeSplitting: true }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    // 5173 is often taken by other projects; fail loudly instead of moving.
    port: 5180,
    strictPort: true,
    // Send /api/* to the FastAPI dev server, so the browser sees one origin.
    proxy: {
      '/api': 'http://127.0.0.1:8100',
    },
  },
})
