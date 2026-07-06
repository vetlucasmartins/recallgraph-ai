import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'jsdom',
    exclude: ['node_modules/**', '.next/**', 'tests/smoke/**'],
    globals: true,
    setupFiles: ['./vitest.setup.ts']
  }
})
