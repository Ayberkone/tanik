// Regenerates docs/img/*.png from the real local stack (no mocked responses).
//
//   make samples && make demo
//   (cd apps/client && npm ci)        # provides @playwright/test + its Chromium
//   node scripts/readme-screenshots.mjs "$PWD"
//   make down
//
// Enrols samples/iris/subject1_a.png as a new subject (it stays in the demo's
// template volume), verifies subject1_b.png (same eye -> match) and
// subject2_a.png (other eye -> no match). Chromium gets a fake camera because
// the iris pages mount the Camera tab first; without one, headless Chromium
// fails the camera and the capture state blocks the upload path (BACKLOG.md).
import { createRequire } from 'node:module'
import path from 'node:path'

const root = process.argv[2]
const require = createRequire(path.join(root, 'apps/client/package.json'))
const { chromium } = require('@playwright/test')

const BASE = 'http://localhost:3000'
const out = (n) => path.join(root, 'docs/img', n)
const s = (n) => path.join(root, 'samples', n)

const browser = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] })
const ctx = await browser.newContext({ permissions: ['camera'], viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1 })
const page = await ctx.newPage()
page.setDefaultTimeout(120_000)

async function shot(name) {
  const bottom = await page.evaluate(() => Math.max(...[...document.querySelectorAll('main > *')].map(e => e.getBoundingClientRect().bottom)))
  await page.screenshot({ path: out(name), clip: { x: 240, y: 0, width: 800, height: Math.ceil(bottom) + 48 } })
}

// 1. home
await page.goto(BASE)
await page.waitForLoadState('networkidle')
await shot('home.png')

// 2. iris enrol subject1_a, then verify subject1_b (same eye) -> match
await page.goto(`${BASE}/enroll`)
await page.getByLabel(/Display name/i).fill('Sample subject 1')
await page.getByRole('tab', { name: /Upload file/i }).click()
await page.locator('input[type="file"]').setInputFiles(s('iris/subject1_a.png'))
await page.getByRole('button', { name: /^Enroll$/ }).click()
await page.getByText('Enrollment created.').waitFor()
await shot('iris-enroll.png')
const href = await page.getByRole('link', { name: /Verify this subject/i }).getAttribute('href')
const subjectId = new URL(href, BASE).searchParams.get('subject_id')
console.log('subject', subjectId)

await page.goto(`${BASE}/verify?subject_id=${subjectId}`)
await page.waitForLoadState('networkidle')
await page.getByRole('tab', { name: /Upload file/i }).click()
await page.locator('input[type="file"]').setInputFiles(s('iris/subject1_b.png'))
await page.getByRole('button', { name: /^Verify$/ }).click()
await page.getByText(/Match — same iris/).waitFor()
await shot('iris-verify-match.png')

// 3. same subject, different eye -> no match
await page.goto(`${BASE}/verify?subject_id=${subjectId}`)
await page.waitForLoadState('networkidle')
await page.getByRole('tab', { name: /Upload file/i }).click()
await page.locator('input[type="file"]').setInputFiles(s('iris/subject2_a.png'))
await page.getByRole('button', { name: /^Verify$/ }).click()
await page.getByText(/No match — different iris/).waitFor()
await shot('iris-verify-nomatch.png')

await browser.close()
