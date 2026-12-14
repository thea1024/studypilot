// Read-only queries plus temporary QA conversations. Deletes only threads this run created.
import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import assert from 'node:assert/strict'
const base = 'http://127.0.0.1:5173'
const dir = '../data/screenshots'
await mkdir(dir, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
const api = await browser.newContext({ baseURL: base, viewport: { width: 1440, height: 960 } })
const page = await api.newPage()
page.setDefaultTimeout(15000)
const home = await (await api.request.get('/api/home')).json()
assert(!home.external && home.provider === 'compatible')
const ai = home.courses.find((c) => c.name === '人工智能理论基础')
const opt = home.courses.find((c) => c.name === '最优化理论与算法')
const created = new Set()
const errors = []
page.on('pageerror', (err) => errors.push(err.message))
async function shot(name) {
  await page.waitForTimeout(350)
  await page.screenshot({ path: dir + '/' + name + '.png' })
}
async function query(course, q, mode) {
  await page.goto('/#chat/' + course.id + '/')
  await page.locator('.suggestions').waitFor()
  await page
    .locator('.seg')
    .getByText(mode === 'expand' ? '知识拓展' : '严格知识库', { exact: true })
    .click()
  await page.locator('textarea').fill(q)
  const resp = page.waitForResponse((r) => r.url().endsWith('/api/v1/ask'))
  await page.getByTitle('发送问题').click()
  const turn = await (await resp).json()
  if (turn.thread_id) created.add(turn.thread_id)
  assert.equal(turn.course_id, course.id)
  assert.equal(turn.result.error, null)
  assert.equal(turn.result.mode, mode || 'strict')
  await page.locator('.turn').waitFor()
  console.log(
    q,
    turn.result.evidence_status,
    turn.result.citations.map((x) => x.page_or_section),
    turn.result.external_knowledge_sections.length,
  )
  return turn.result
}
try {
  await page.goto(base)
  const a = await query(ai, '前馈神经网络中信息是如何传递的？')
  assert(a.citations.some((x) => x.page === 5 && x.file_name.includes('第1章')))
  await page.locator('.citations button').first().click()
  await page.locator('.evidence').waitFor()
  await shot('evidence')
  await page.getByTitle('收藏问答').click()
  await page.getByTitle('取消收藏').waitFor()
  await page.getByText('收藏证据').click()
  await page.getByText('已收藏', { exact: true }).waitFor()
  await page.locator('.sidebar').getByText('复习中心').click()
  await page.locator('.review').first().waitFor()
  await shot('review-example')
  await page.locator('.sidebar').getByText('RAG 实验室').click()
  await page.getByText('查询向量').click()
  await shot('trace')
  const b = await query(opt, '期末考试占总成绩的比例是多少？')
  assert(b.derived_sections.length)
  await page.locator('.katex').first().waitFor()
  await shot('derived')
  const c = await query(opt, '前馈神经网络中信息是如何传递的？')
  assert(c.refusal_reason && !c.citations.length)
  await shot('refusal')
  const d = await query(ai, '前馈神经网络中信息是如何传递的？', 'expand')
  assert(d.external_knowledge_sections.length)
  await page.getByText('模型补充，未经课程资料验证').waitFor()
  await shot('expanded')
  const multi = await query(ai, '感知器主要求解什么问题？同时说明 UNet 如何下采样？')
  assert(multi.answer.includes('第 2 项'))
  await shot('compound')
  assert.deepEqual(errors, [])
} finally {
  for (const tid of created) await api.request.delete('/api/threads/' + tid)
  await browser.close()
}
