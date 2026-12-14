import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
const dir = '../data/screenshots'
await mkdir(dir, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  page.on('pageerror', (e) => console.error(e.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') console.error(msg.text())
  })
  page.setDefaultTimeout(12000)
  await page.goto('http://127.0.0.1:5173/', { waitUntil: 'networkidle' })
  async function snap(name) {
    await page.waitForTimeout(420)
    console.log(
      name,
      await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth })),
    )
    await page.screenshot({ path: dir + '/' + name + '.png', fullPage: true })
  }
  await snap('dashboard')
  await page.setViewportSize({ width: 1280, height: 830 })
  await page.screenshot({ path: dir + '/laptop.png' })
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.locator('.sidebar').getByText('课程中心').click()
  await page.locator('.cards').waitFor()
  await snap('courses')
  await page.getByText('人工智能理论基础', { exact: true }).first().click()
  await page.locator('.docRow').first().waitFor()
  await snap('course')
  await page.getByText('开始问答').click()
  await page.locator('.suggestions').waitFor()
  await snap('chat')
  await page.locator('.sidebar').getByText('复习中心').click()
  await snap('review')
  await page.locator('.sidebar').getByText('RAG 实验室').click()
  await page.getByText('评测中心').click()
  await page.locator('.chart').waitFor()
  await page.waitForTimeout(800)
  await page.screenshot({ path: dir + '/evaluation-summary.png' })
  await snap('evaluation')
  await page.locator('.chart').scrollIntoViewIfNeeded()
  await page.locator('.chart').screenshot({ path: dir + '/metrics.png' })
  await page.getByText('检索对比').click()
  await page.getByText('开始对比').click()
  await page.locator('.hit').first().waitFor()
  await snap('playground')
  await page.setViewportSize({ width: 390, height: 844 })
  await snap('mobileLab')
  await page.goto('http://127.0.0.1:5173/', { waitUntil: 'networkidle' })
  await snap('mobile')
} finally {
  await browser.close()
}
