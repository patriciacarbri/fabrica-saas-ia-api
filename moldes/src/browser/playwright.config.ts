import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'tests',
  outputDir: `${process.env.HOME}/results`,
  forbidOnly: true,
  // A test that only passes the second time is a defect to fix, not to hide.
  retries: 0,
  timeout: 45_000,
  use: { baseURL: 'http://localhost:5173', locale: 'pt-BR' },
})
