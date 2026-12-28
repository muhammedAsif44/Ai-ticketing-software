import { defineConfig } from '@playwright/test'

// End-to-end tests drive the real app in the installed Google Chrome.
// They need the API (port 8100) and the web app (port 5180) running with the
// seed data loaded: `uv run python -m app.seed` in apps/api.
export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  expect: { timeout: 10_000 },
  workers: 1,
  reporter: 'list',
  use: {
    channel: 'chrome',
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: 'uv run fastapi dev app/main.py --port 8100',
      cwd: '../api',
      url: 'http://127.0.0.1:8100/api/health',
      reuseExistingServer: true,
      timeout: 60_000,
    },
    {
      command: 'pnpm dev',
      url: 'http://localhost:5180',
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
})
