import { expect, test } from '@playwright/test'

import { FIXTURE_PNG } from './fixtures'

// Regression: clicking "Verify this subject" after an enrolment opened a verify
// page whose submit button never enabled. The page's mount effect read the
// render-time store snapshot (still the enrol page's SUCCESS) and so skipped
// startCapture. A full page load hid the bug; only client-side navigation shows it.
const flows = [
  {
    modality: 'iris',
    enrollPath: '/enroll',
    body: { finger_position: undefined, eye_side: 'left', template_version: 'open-iris/1.11.1' },
  },
  {
    modality: 'fingerprint',
    enrollPath: '/fingerprint/enroll',
    body: { finger_position: 'right_index', eye_side: undefined, template_version: 'sourceafis/3.18.1' },
  },
]

for (const f of flows) {
  test(`${f.modality}: enrol → "Verify this subject" link → verify can submit`, async ({ page }) => {
    await page.route(`**/api/v1/${f.modality}/enroll`, (route) =>
      route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          request_id: 'rid-link-1',
          subject_id: '11111111-2222-3333-4444-555555555555',
          display_name: null,
          enrolled_at: '2026-12-15T10:00:00+00:00',
          modality: f.modality,
          ...f.body,
        }),
      }),
    )

    await page.goto(f.enrollPath)
    if (f.modality === 'iris') await page.getByRole('tab', { name: /Upload file/i }).click()
    await page.locator('input[type="file"]').setInputFiles(FIXTURE_PNG)
    await page.getByRole('button', { name: /^Enroll$/ }).click()
    await expect(page.getByText('Enrollment created.')).toBeVisible()

    await page.getByRole('link', { name: /Verify this subject/i }).click()
    await expect(page).toHaveURL(/verify\?subject_id=11111111/)
    if (f.modality === 'iris') await page.getByRole('tab', { name: /Upload file/i }).click()
    await page.locator('input[type="file"]').setInputFiles(FIXTURE_PNG)
    await expect(page.getByRole('button', { name: /^Verify$/ })).toBeEnabled()
  })
}
