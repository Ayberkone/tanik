import { defineConfig, devices } from '@playwright/test'

// Live-stack smoke check: the "stranger run" before a launch or a tag.
// Unlike playwright.config.ts (mocked backend, bundled Chromium), this drives
// the real stack that `make demo` starts, in installed Google Chrome, with the
// real sample images from `make samples`. Nothing is mocked. Not run in CI:
// it needs Docker, the samples and a Chrome install.
//
//   make samples && make demo
//   cd apps/client && npm run test:live
//   make down
//
// TANIK_CLIENT_URL / SAMPLES_DIR override the defaults, as in scripts/demo.sh
// and scripts/fetch-samples.sh.
export default defineConfig({
  testDir: './tests/live',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: 'list',
  // A cold open-iris pipeline run on the first request can take several seconds.
  timeout: 120_000,
  use: {
    baseURL: process.env.TANIK_CLIENT_URL ?? 'http://localhost:3000',
    channel: 'chrome',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      // A stranger who blocks the camera prompt must still get through by upload.
      name: 'chrome-camera-denied',
      use: {
        ...devices['Desktop Chrome'],
        channel: 'chrome',
        launchOptions: { args: ['--deny-permission-prompts'] },
      },
    },
    {
      name: 'chrome-fake-camera',
      use: {
        ...devices['Desktop Chrome'],
        channel: 'chrome',
        permissions: ['camera'],
        launchOptions: {
          args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'],
        },
      },
    },
  ],
})
