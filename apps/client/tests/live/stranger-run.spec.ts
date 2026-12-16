import { existsSync } from 'node:fs'
import path from 'node:path'

import { expect, test } from '@playwright/test'

// Real end-to-end path against `make demo`: enrol an iris by upload, follow the
// "Verify this subject" link, verify a second image of the same eye by upload.
// The open-iris demo images subject1_a / subject1_b are the same eye, so the
// real pipeline must say "Match". See playwright.live.config.ts for how to run.
const samples = process.env.SAMPLES_DIR ?? path.resolve(__dirname, '../../../../samples')
const ENROL_IMG = path.join(samples, 'iris', 'subject1_a.png')
const PROBE_IMG = path.join(samples, 'iris', 'subject1_b.png')

test('iris: enrol → "Verify this subject" → verify by upload matches', async ({ page }) => {
  for (const f of [ENROL_IMG, PROBE_IMG]) {
    if (!existsSync(f)) throw new Error(`missing ${f}: run \`make samples\` first (or set SAMPLES_DIR)`)
  }
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(`console: ${m.text()}`)
  })

  await page.goto('/enroll')
  await page.getByRole('tab', { name: /Upload file/i }).click()
  await page.locator('input[type="file"]').setInputFiles(ENROL_IMG)
  await page.getByRole('button', { name: /^Enroll$/ }).click()
  await expect(page.getByText('Enrollment created.')).toBeVisible({ timeout: 90_000 })

  await page.getByRole('link', { name: /Verify this subject/i }).click()
  await expect(page).toHaveURL(/verify\?subject_id=/)
  await page.getByRole('tab', { name: /Upload file/i }).click()
  await page.locator('input[type="file"]').setInputFiles(PROBE_IMG)
  await page.getByRole('button', { name: /^Verify$/ }).click()
  await expect(page.getByText('Match — same iris')).toBeVisible({ timeout: 90_000 })

  expect(errors).toEqual([])
})
