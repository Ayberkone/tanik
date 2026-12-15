import { expect, test, type Page } from '@playwright/test'

import { FIXTURE_PNG } from './fixtures'

// A stranger who blocks the camera prompt (or has no camera) must still be able
// to use the Upload tab. Regression: the camera error used to move the page's
// capture store to FAILED, which left Enroll/Verify disabled after an upload.
// The project config grants a fake camera, so each test makes getUserMedia
// reject the way the browser does. The e2e server runs in dev mode, where that
// illegal transition throws instead of reaching FAILED (production logs it and
// moves on, which is what users saw), so each test also fails on the
// "Illegal capture-state transition" error itself.
const failures = [
  { name: 'permission denied', error: 'NotAllowedError', message: 'Permission denied' },
  { name: 'no camera device', error: 'NotFoundError', message: 'Requested device not found' },
]

async function breakCamera(page: Page, error: string, message: string): Promise<string[]> {
  const illegal: string[] = []
  const note = (text: string) => {
    if (/Illegal capture-state transition/.test(text)) illegal.push(text)
  }
  page.on('console', (m) => note(m.text()))
  page.on('pageerror', (e) => note(e.message))
  await page.addInitScript(
    ([name, msg]) => {
      navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException(msg, name))
    },
    [error, message],
  )
  return illegal
}

for (const f of failures) {
  test(`enroll: camera ${f.name} → upload still submits`, async ({ page }) => {
    const illegal = await breakCamera(page, f.error, f.message)
    await page.route('**/api/v1/iris/enroll', (route) =>
      route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          request_id: 'rid-cam-1',
          subject_id: '11111111-2222-3333-4444-555555555555',
          display_name: null,
          eye_side: 'left',
          enrolled_at: '2026-12-15T10:00:00+00:00',
          modality: 'iris',
          template_version: 'open-iris/1.11.1',
        }),
      }),
    )

    await page.goto('/enroll')
    // The page itself must not show a failure for a camera problem.
    await expect(page.getByText(/No camera\? Use/)).toBeVisible()
    await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(0)

    await page.getByRole('button', { name: 'Upload file', exact: true }).click()
    await page.locator('input[type="file"]').setInputFiles(FIXTURE_PNG)
    await page.getByRole('button', { name: /^Enroll$/ }).click()
    await expect(page.getByText('Enrollment created.')).toBeVisible()
    expect(illegal).toEqual([])
  })
}

test('verify: camera permission denied → upload still submits', async ({ page }) => {
  const illegal = await breakCamera(page, 'NotAllowedError', 'Permission denied')
  await page.goto('/verify?subject_id=11111111-2222-3333-4444-555555555555')
  await page.getByRole('tab', { name: /Upload file/i }).click()
  await page.locator('input[type="file"]').setInputFiles(FIXTURE_PNG)
  await expect(page.getByRole('button', { name: /^Verify$/ })).toBeEnabled()
  expect(illegal).toEqual([])
})
