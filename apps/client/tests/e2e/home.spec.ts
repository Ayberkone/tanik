import { expect, test } from '@playwright/test'

test('home page renders TANIK header and the four flow entry points', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'TANIK' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Enroll iris/i })).toBeVisible()
  await expect(page.getByRole('link', { name: /Verify iris/i })).toBeVisible()
  await expect(page.getByRole('link', { name: /Enroll fingerprint/i })).toBeVisible()
  await expect(page.getByRole('link', { name: /Verify fingerprint/i })).toBeVisible()
})

test('home page surfaces "unreachable" when the backend is down', async ({ page }) => {
  // The dev server's NEXT_PUBLIC_API_BASE_URL points at a closed port,
  // so the server-render of /api/v1/health will always fail here.
  await page.goto('/')
  const status = page.getByLabel(/Inference service status/i)
  await expect(status).toContainText(/unreachable/i)
})

// Regression guards for the first-impression fixes in v0.1.0 (README
// screenshots exposed all three): scaffold tab title, the self-referencing
// --font-sans var that dropped the whole UI to a serif fallback, and the
// nowrap card text that overflowed once the real font loaded.
test('home page has the TANIK tab title, not the Next.js scaffold one', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveTitle(/TANIK/)
  await expect(page).not.toHaveTitle(/Create Next App/)
})

test('body text renders in Geist, not a serif fallback', async ({ page }) => {
  await page.goto('/')
  const fontFamily = await page.evaluate(() => getComputedStyle(document.body).fontFamily)
  // next/font names the family "Geist" (or "__Geist_<hash>" in some builds).
  expect(fontFamily).toMatch(/Geist/i)
})

test('flow cards wrap their description instead of overflowing', async ({ page }) => {
  await page.setViewportSize({ width: 800, height: 900 })
  await page.goto('/')
  const card = page.getByRole('link', { name: /Enroll iris/i })
  await expect(card).toBeVisible()
  const overflow = await card.evaluate((el) => el.scrollWidth - el.clientWidth)
  expect(overflow).toBeLessThanOrEqual(1)
})
