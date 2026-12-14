import { useState, useEffect } from 'react'
import { BarChart3, Play, Download, Trash2 } from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Legend,
  Tooltip,
} from 'recharts'
import { api, useGet, useApp, format, Empty, Loading } from './shared'
type Plan = {
  course_id: string
  kind: string
  split: string
  limit: number
  budget: number
  threshold: number
  top_k: number
  consent: boolean
}
type Snapshot = Plan & {
  pipeline_version?: string
  model: string
  upper: number
  external: boolean
  count: number
  max_budget: number
  actual_calls?: number
  encoder: string
}
type Row = {
  arm: string
  case: {
    question: string
    question_id: string
    reference_answer: string
    expected_evidence: unknown[]
    annotation_status: string
  }
  bad: boolean
  ms: number
  scores: Record<string, number | null>
  answer?: { answer: string; refusal_reason: string }
  hits: unknown[]
}
type Job = {
  id: string
  status: string
  done: number
  total: number
  config: Snapshot
  created_at: string
  error: string
  results: Row[]
  metrics: Record<string, Record<string, number | null>>
}
const names: Record<string, string> = {
  compare: 'A / B / C 三组对照',
  enhanced: 'C 增强问答',
  ablation: 'Dense / Hybrid 检索消融',
}
const labels: Record<string, string> = {
  recall: 'Recall@K',
  mrr: 'MRR',
  accuracy: '答案准确率 · 规则',
  faithfulness: '忠实度 · 原句匹配',
  validity: '引用有效率',
  support: '引用支持率',
  unsupported_rate: '无依据回答率',
  correct_refusal: '正确拒答率',
  wrong_refusal: '错误拒答率',
  coverage: '回答覆盖率',
  p50_ms: 'P50 延迟 (ms)',
  p95_ms: 'P95 延迟 (ms)',
  tokens: '平均 Token',
  cost_usd: '平均费用 (USD)',
  human_accuracy: '人工准确率',
}
const pct = (v?: number | null) => (v == null ? 'N/A' : (v * 100).toFixed(1) + '%')
export default function Evaluation() {
  const { c: current, notify, remove } = useApp(),
    c = current!
  const [plan, set] = useState<Plan>({
    course_id: c.id,
    kind: 'ablation',
    split: 'dev',
    limit: 50,
    budget: 100,
    threshold: 0.35,
    top_k: 5,
    consent: false,
  })
  const [info, estimate] = useState<Snapshot>(),
    [error, fail] = useState(''),
    [key, select] = useState(''),
    [busy, work] = useState(false)
  const list = useGet<Job[]>('/courses/' + c.id + '/runs')
  useEffect(() => {
    let alive = true
    estimate(undefined)
    fail('')
    api<Snapshot>('/eval/estimate', 'POST', plan)
      .then((r) => {
        if (alive) estimate(r)
      })
      .catch((e) => {
        if (alive) fail(e.message)
      })
    return () => {
      alive = false
    }
  }, [plan])
  async function run() {
    work(true)
    try {
      const job = await api<Job>('/eval', 'POST', plan)
      select(job.id)
      list.refresh()
    } catch (e) {
      notify((e as Error).message, true)
    } finally {
      work(false)
    }
  }
  const id = key || list.data?.[0]?.id
  const blocked =
    info &&
    (info.upper > Math.min(plan.budget, info.max_budget) || (!info.model && plan.kind === 'compare'))
  return (
    <>
      <h3 className="row">
        <BarChart3 />
        Evaluation Center
      </h3>
      <p>
        A 为无资料模型，B 为向量检索与基础提示，C
        为混合检索与证据校验。开发集用于调参，测试集用于最终报告。
      </p>
      <section className="box evaluation">
        <div className="plan">
          <label>
            实验方案
            <select
              value={plan.kind}
              onChange={(e) => set({ ...plan, kind: e.target.value, consent: false })}
            >
              {Object.entries(names).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            数据划分
            <select
              value={plan.split}
              onChange={(e) => set({ ...plan, split: e.target.value, consent: false })}
            >
              <option value="dev">开发集</option>
              <option value="test">测试集</option>
            </select>
          </label>
          {(
            [
              ['limit', '题数上限'],
              ['top_k', 'Top-K'],
              ['budget', '请求预算'],
            ] as const
          ).map(([k, label]) => (
            <label key={k}>
              {label}
              <input
                type="number"
                min={k === 'budget' ? 0 : 1}
                value={plan[k]}
                onChange={(e) => set({ ...plan, [k]: Number(e.target.value), consent: false })}
              />
            </label>
          ))}
          {plan.kind !== 'ablation' && (
            <label>
              证据阈值
              <input
                type="number"
                min=".05"
                max="1"
                step=".05"
                value={plan.threshold}
                onChange={(e) => set({ ...plan, threshold: +e.target.value, consent: false })}
              />
            </label>
          )}
        </div>
        {error ? (
          <p className="danger">{error}</p>
        ) : !info ? (
          <Loading />
        ) : !info.count ? (
          <div className="warning">该课程此划分暂无题目。可按文档在本地添加题库，或切换至演示课程。</div>
        ) : (
          <>
            {info.external && (
              <label className="warning row">
                <input
                  type="checkbox"
                  checked={plan.consent}
                  onChange={(e) => set({ ...plan, consent: e.target.checked })}
                />
                同意本次向外部模型发送题目及相关课程文本，可能产生费用。
              </label>
            )}
            <div className="spread estimate">
              <p>
                {info.count} 题 · 预计最多 {info.upper} 次模型 API 请求 ·{' '}
                {info.external ? '含外部调用' : '仅本机'} · 串行执行
                <br />
                <small>
                  {info.model || '本地摘录'} · {info.encoder} · 系统上限 {info.max_budget} 次
                </small>
              </p>
              <button
                className="primary"
                disabled={busy || blocked || (info.external && !plan.consent)}
                onClick={run}
              >
                <Play />
                开始评测
              </button>
            </div>
            {blocked && (
              <p className="danger">
                {!info.model ? '需启用生成模型' : '超出请求预算，请减少题数或调整预算'}
              </p>
            )}
          </>
        )}
      </section>
      <div className="spread section">
        <h2>历史实验</h2>
        <button className="textBtn" onClick={list.refresh}>
          刷新
        </button>
      </div>
      {list.status ||
        (!id ? (
          <Empty>本课程还没有评测记录</Empty>
        ) : (
          <>
            <div className="row">
              <select
                className="grow"
                aria-label="历史实验"
                value={id}
                onChange={(e) => select(e.target.value)}
              >
                {list.data?.map((j) => (
                  <option key={j.id} value={j.id}>
                    {format(j.created_at)} · {names[j.config.kind]} · {j.config.split} · {j.config.count}{' '}
                    题 · v{j.config.pipeline_version || '1.0'} · {j.id.slice(0, 5)}
                  </option>
                ))}
              </select>
              <button
                className="icon"
                title="删除实验"
                onClick={() =>
                  remove('删除实验？', '将停止正在执行的实验并移除全部结果。', async () => {
                    await api('/runs/' + id, 'DELETE')
                    list.set([])
                    select('')
                    list.refresh()
                  })
                }
              >
                <Trash2 />
              </button>
            </div>
            <Report key={id} id={id} />
          </>
        ))}
    </>
  )
}
function Report({ id }: { id: string }) {
  const { data: j, status, refresh } = useGet<Job>('/runs/' + id)
  const [bad, filter] = useState(false)
  useEffect(() => {
    if (j?.status !== 'running') return
    const t = setInterval(refresh, 1200)
    return () => clearInterval(t)
  }, [j?.status])
  if (!j) return status
  const arms = Object.keys(j.metrics)
  const graph = Object.keys(labels)
    .slice(0, 10)
    .filter((k) => arms.some((a) => j.metrics[a][k] != null))
    .map((k) => ({
      name: labels[k].split(' ·')[0],
      ...Object.fromEntries(
        arms.map((a) => [a, j.metrics[a][k] == null ? null : Math.round(j.metrics[a][k]! * 1000) / 10]),
      ),
    }))
  return (
    <section className="evaluation box">
      <div className="spread wrap">
        <b>
          {j.status === 'running' ? '正在运行' : j.status === 'completed' ? '已完成' : '运行失败'} ·{' '}
          {j.done} / {j.total}
        </b>
        <div className="row">
          {['csv', 'json'].map((fmt) => (
            <a key={fmt} className="textBtn" href={'/api/runs/' + id + '/export?fmt=' + fmt}>
              <Download />
              {fmt.toUpperCase()}
            </a>
          ))}
        </div>
      </div>
      <progress value={j.done} max={j.total} />
      {j.error && <div className="warning">{j.error}</div>}
      <details>
        <summary>
          实验配置快照 · 已发出 {j.config.actual_calls || 0} 次请求 · {j.config.pipeline_version || '1.0'}
        </summary>
        <pre>{JSON.stringify(j.config, null, 2)}</pre>
      </details>
      {graph.length > 0 && (
        <>
          <div className="chart">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={graph}>
                <CartesianGrid vertical={false} stroke="#ededf4" />
                <XAxis dataKey="name" fontSize={11} />
                <YAxis domain={[0, 100]} unit="%" fontSize={11} width={46} />
                <Tooltip />
                <Legend />
                {arms.map((a, i) => (
                  <Bar
                    key={a}
                    dataKey={a}
                    radius={[4, 4, 0, 0]}
                    fill={['#8e85db', '#57b8a7', '#eda956'][i]}
                    maxBarSize={42}
                  />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p>自动指标按候选标注和规则计算。N/A 表示无适用样本、未提供用量或价格未知。人工判定单列。</p>
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  <th>指标</th>
                  {arms.map((a) => (
                    <th key={a}>{a}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(labels).map(([k, name]) => (
                  <tr key={k}>
                    <td>{name}</td>
                    {arms.map((a) => (
                      <td key={a}>
                        {k.includes('_ms') || ['tokens', 'cost_usd'].includes(k)
                          ? (j.metrics[a][k] ?? 'N/A')
                          : pct(j.metrics[a][k])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="spread section">
        <h3>逐题分析</h3>
        <label className="row">
          <input type="checkbox" checked={bad} onChange={(e) => filter(e.target.checked)} />
          仅看 Bad Case
        </label>
      </div>
      {j.results.map((r, i) =>
        bad && !r.bad ? null : (
          <details key={i}>
            <summary>
              {r.bad ? '△ ' : ''}
              {r.arm} · {r.case.question_id} · {r.case.question}
            </summary>
            <p>
              参考答案 · {r.case.reference_answer} ·{' '}
              {r.case.annotation_status === 'ai_generated'
                ? 'AI 候选，未人工审核'
                : r.case.annotation_status}
            </p>
            {r.answer && <pre>{r.answer.answer}</pre>}
            <p>
              Recall@K {pct(r.scores.recall)} · 用时 {r.ms} ms
            </p>
            <div className="warning">
              {r.scores.recall != null && r.scores.recall < 1
                ? '未找全标注片段，请对照召回排名。'
                : r.scores.accuracy === 0
                  ? '未满足参考答案或拒答要求，请复核证据和措辞。'
                  : r.scores.unsupported_rate
                    ? '存在未通过原句匹配的陈述，请检查语义。'
                    : '未触发自动异常规则。'}
            </div>
            {j.status === 'completed' && r.answer && (
              <div className="row">
                人工复核
                {[1, 0].map((v) => (
                  <button
                    key={v}
                    className={r.scores.human_accuracy === v ? 'primary' : 'outlineBtn'}
                    onClick={async () => {
                      await api('/runs/' + id + '/grade/' + i + '?correct=' + !!v, 'PUT')
                      refresh()
                    }}
                  >
                    {v ? '正确' : '错误'}
                  </button>
                ))}
              </div>
            )}
            <details>
              <summary>查看标注、排名与原文</summary>
              <pre>
                {JSON.stringify(
                  { expected: r.case.expected_evidence, hits: r.hits, scores: r.scores },
                  null,
                  2,
                )}
              </pre>
            </details>
          </details>
        ),
      )}
      {bad && !j.results.some((r) => r.bad) && <Empty>当前没有被规则标记的异常</Empty>}
    </section>
  )
}
