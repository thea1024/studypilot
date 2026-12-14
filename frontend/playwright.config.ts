import { defineConfig } from '@playwright/test'
import { existsSync } from 'node:fs'
export default defineConfig({
  testDir: 'tests',
  workers: 1,
  timeout: 45000,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:8001',
    viewport: { width: 1440, height: 960 },
    launchOptions: process.env.CHROME_PATH
      ? { executablePath: process.env.CHROME_PATH }
      : existsSync('/Applications/Google Chrome.app')
        ? { channel: 'chrome' }
        : {},
  },
  webServer: {
    command: '../.venv/bin/python ../scripts/e2e_server.py',
    url: 'http://127.0.0.1:8001/api/home',
    reuseExistingServer: false,
  },
})
