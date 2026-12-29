import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Same origin for pages and API, as in production, so session cookies need no exceptions.
const backend = process.env.BACKEND_URL ?? 'http://backend:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: Object.fromEntries(
      ['/api', '/_allauth', '/admin', '/static'].map((path) => [path, { target: backend }]),
    ),
  },
  test: { environment: 'jsdom', restoreMocks: true, unstubGlobals: true, fsModuleCache: false },
})
