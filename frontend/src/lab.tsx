import Evaluation from './eval'
import { useState } from 'react'
import { Activity, GitCompareArrows, Play, ChevronRight, FileText } from 'lucide-react'
import { type Cite, api, useGet, Turn, useApp, Status, Empty, samples, format } from './shared'
import './lab.css'
type Step = {
  name: string
  ms: number
  model?: string
  usage?: { total_tokens: number }
  status: string
  params: unknown
  input: unknown
  output: unknown
  error: string
}
type Summary = { id: string; question: string; created_at: string }
type SearchResult = {
  ms: number
  index_version: string
  tokens: number
  hits: (Cite & { score: number; rank: number })[]
  assessment: { status: string; missing: string[] }
}
const initial = {
  size: 512,
  overlap: 64,
  top_k: 5,
  candidates: 20,
  strategy: 'dense',
  threshold: 0.35,
  rerank: false,
}
type Config = typeof initial
export default function Lab() {
  const [tab, choose] = useState(0)
  return (
    <div className="content lab">
      <h1>RAG 实验室</h1>
      <div className="tabs">
        {['执行链路', '检索对比', '评测中心'].map((v, i) => (
          <button key={v} className={tab === i ? 'on' : ''} onClick={() => choose(i)}>
            {v}
          </button>
        ))}
      </div>
      {tab === 0 ? <Explorer /> : tab === 1 ? <Playground /> : <Evaluation />}
    </div>
  )
}
function Explorer() {
  const { c: current, refresh, notify } = useApp(),
    c = current!
  const list = useGet<Summary[]>('/courses/' + c.id + '/traces')
  const [query, set] = useState(samples(c)[0] || ''),
    [busy, work] = useState(false),
    [key, pick] = useState('')
  const id = key || list.data?.[0]?.id
  async function ask() {
    work(true)
    try {
      const t = await api<Turn>('/v1/ask', 'POST', { course_id: c.id, question: query })
      pick(t.result.trace_id)
      list.refresh()
      await refresh()
    } catch (e) {
      notify((e as Error).message, true)
    } finally {
      work(false)
    }
  }
  return (
    <>
      <h3 className="row">
        <Activity />
        Pipeline Explorer
      </h3>
      <p>查看每次问答的真实输入、输出与耗时。运行后将保存为一段新的课程对话。</p>
      <div className="row query">
        <input value={query} placeholder="输入要调试的问题" onChange={(e) => set(e.target.value)} />
        <button disabled={!query.trim() || busy} className="primary" onClick={ask}>
          <Play />
          {busy ? '正在运行…' : '运行问答'}
        </button>
      </div>
      {list.status ||
        (!id ? (
          <Empty>发送一次问答后，即可回放执行链路。</Empty>
        ) : (
          <>
            <select
              className="history"
              aria-label="追踪历史"
              value={id}
              onChange={(e) => pick(e.target.value)}
            >
              {list.data?.map((t) => (
                <option value={t.id} key={t.id}>
                  {format(t.created_at)} · {t.question}
                </option>
              ))}
            </select>
            <Timeline key={id} id={id} />
          </>
        ))}
    </>
  )
}
function Timeline({ id }: { id: string }) {
  const { data, status } = useGet<{ stages: Step[] }>('/traces/' + id)
  const [sel, pick] = useState(0)
  if (!data) return status
  const s = data.stages[sel]
  return (
    <>
      <div className="spread traceLabel">
        <small>Trace ID · {id}</small>
        <small>供应商未返回的用量显示为 N/A</small>
      </div>
      <div className="timeline box">
        <div>
          {data.stages.map((v, i) => (
            <button
              key={i}
              onClick={() => pick(i)}
              className={'stage ' + (sel === i ? 'active ' : '') + v.status}
            >
              <span>{i + 1}</span>
              {v.name}
              <small>{v.status === 'skipped' ? '跳过' : v.ms + ' ms'}</small>
              <ChevronRight />
            </button>
          ))}
        </div>
        <div className="step">
          <div className="spread">
            <h3>{s.name}</h3>
            <code>{s.status}</code>
          </div>
          <p>
            {s.model || '程序处理'} · {s.ms} ms · Token {s.usage?.total_tokens ?? 'N/A'}
          </p>
          {s.error && <div className="warning">{s.error}</div>}
          {['参数', '输入', '输出'].map((t, i) => (
            <div key={t}>
              <h4>{t}</h4>
              <pre>{JSON.stringify([s.params, s.input, s.output][i], null, 2)}</pre>
            </div>
          ))}
        </div>
      </div>
    </>
  )
}
function Playground() {
  const { c, notify } = useApp()
  const [query, set] = useState(samples(c)[0] || ''),
    [busy, work] = useState(false)
  const [configs, configure] = useState<Config[]>([initial, { ...initial, strategy: 'hybrid' }]),
    [results, show] = useState<SearchResult[]>([])
  const clear = () => show([])
  async function compare() {
    work(true)
    clear()
    try {
      const results = []
      for (const config of configs)
        results.push(
          await api<SearchResult>('/v1/retrieve', 'POST', { question: query, course_id: c!.id, config }),
        )
      show(results)
    } catch (e) {
      notify((e as Error).message, true)
    } finally {
      work(false)
    }
  }
  return (
    <>
      <h3 className="row">
        <GitCompareArrows />
        Retrieval Playground
      </h3>
      <p>
        同一问题，独立索引对比。首次使用新切片参数会构建实验索引，耗时包含建库。分数仅供同一路排序参考。
      </p>
      <div className="row query">
        <input
          value={query}
          disabled={busy}
          placeholder="输入检索问题"
          onChange={(e) => {
            set(e.target.value)
            clear()
          }}
        />
        <button className="primary" disabled={busy || !query.trim()} onClick={compare}>
          <Play />
          {busy ? '构建与检索中…' : '开始对比'}
        </button>
      </div>
      <div className="compare">
        {configs.map((conf, i) => (
          <ConfigCard
            key={i}
            config={conf}
            index={i}
            result={results[i]}
            disabled={busy}
            update={(changes) => {
              configure(configs.map((c, j) => (j === i ? { ...c, ...changes } : c)))
              clear()
            }}
          />
        ))}
      </div>
    </>
  )
}
function ConfigCard({
  config,
  index,
  result,
  disabled,
  update,
}: {
  config: Config
  index: number
  result?: SearchResult
  disabled: boolean
  update: (x: Partial<Config>) => void
}) {
  const { source } = useApp()
  return (
    <div>
      <fieldset disabled={disabled} className="box settings">
        <div className="spread">
          <h3>配置 {index ? 'B' : 'A'}</h3>
          <select
            aria-label={'检索策略' + index}
            value={config.strategy}
            onChange={(e) => update({ strategy: e.target.value })}
          >
            {['dense', 'bm25', 'hybrid'].map((v) => (
              <option key={v} value={v}>
                {v.toUpperCase()}
              </option>
            ))}
          </select>
        </div>
        <div className="gridForm">
          {(
            [
              ['size', '切片长度', 64, 1024],
              ['overlap', '重叠长度', 0, config.size / 2],
              ['top_k', 'Top-K', 1, 20],
              ['candidates', '候选数', 1, 80],
              ['threshold', '证据覆盖阈值', 0.05, 1],
            ] as const
          ).map(([k, v, min, max]) => (
            <label key={k}>
              {v}
              <input
                type="number"
                min={min}
                max={max}
                step={k === 'threshold' ? 0.05 : 1}
                value={config[k]}
                onChange={(e) => update({ [k]: Number(e.target.value) })}
              />
            </label>
          ))}
          <label className="row">
            <input
              type="checkbox"
              checked={config.rerank}
              onChange={(e) => update({ rerank: e.target.checked })}
            />
            关键词重排
          </label>
        </div>
      </fieldset>
      {result && (
        <div>
          <div className="spread section">
            <Status value={result.assessment.status} />
            <small>
              {result.ms} ms · {result.tokens} tokens
            </small>
          </div>
          <small>{result.index_version}</small>
          {result.hits.length ? (
            result.hits.map((h) => (
              <div className="box hit" key={h.chunk_id}>
                <div className="spread">
                  <b>
                    #{h.rank} · {h.page_or_section}
                  </b>
                  <code>{h.score.toFixed(5)}</code>
                </div>
                <button className="textBtn" onClick={() => source(h.document_id, h.page)}>
                  <FileText />
                  {h.file_name}
                </button>
                <pre>{h.text}</pre>
              </div>
            ))
          ) : (
            <Empty>本次未召回片段</Empty>
          )}
        </div>
      )}
    </div>
  )
}
