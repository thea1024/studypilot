import { useState, useEffect, useRef } from 'react'
import {
  Bookmark,
  Copy,
  ThumbsUp,
  ThumbsDown,
  SendHorizontal,
  FileText,
  History,
  Plus,
  Trash2,
  X,
  ChevronRight,
  ArrowUpRight,
  ShieldCheck,
  BookOpen,
  Lightbulb,
  Search,
  Quote,
  LoaderCircle,
  MessagesSquare,
  ExternalLink,
} from 'lucide-react'
import Markdown from 'react-markdown'
import math from 'remark-math'
import gfm from 'remark-gfm'
import katex from 'rehype-katex'
import 'katex/dist/katex.min.css'
import { useApp, useGet, api, Turn, Modal, Empty, Status, original, samples, format } from './shared'

function MD({ text }: { text: string }) {
  return (
    <div className="prose">
      <Markdown
        remarkPlugins={[gfm, math]}
        rehypePlugins={[[katex, { trust: false, strict: false, maxExpand: 200 }]]}
        skipHtml
        disallowedElements={['img', 'a']}
        unwrapDisallowed
      >
        {text}
      </Markdown>
    </div>
  )
}
export function Chat() {
  const { c: current, nav, active, home, stars, refresh, review, source, notify, remove } = useApp(),
    c = current!
  const threads = useGet<{ id: string; title: string; updated_at: string }[]>(
    '/courses/' + c.id + '/threads',
  )
  const turns = useGet<Turn[]>(active ? '/threads/' + active : '')
  const [mode, switchMode] = useState('strict'),
    [q, set] = useState(''),
    [pending, busy] = useState(''),
    [history, show] = useState(false),
    [error, fail] = useState('')
  const [side, inspect] = useState<{ t: Turn; i: number }>()
  const bottom = useRef<HTMLDivElement>(null),
    field = useRef<HTMLTextAreaElement>(null)
  const live = useRef(true)
  useEffect(
    () => () => {
      live.current = false
    },
    [],
  )
  useEffect(() => {
    turns.set(undefined)
    inspect(undefined)
    fail('')
  }, [active])
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [turns.data?.length, pending])
  async function submit(question = q) {
    if (!question.trim() || pending) return
    busy(question)
    set('')
    fail('')
    const old = location.hash
    try {
      const t = await api<Turn>('/v1/ask', 'POST', {
        question,
        course_id: c.id,
        thread_id: active || null,
        mode,
      })
      await refresh()
      if (!live.current || old !== location.hash) return
      threads.refresh()
      if (!active) nav('chat', c.id, t.thread_id)
      else turns.refresh()
    } catch (e) {
      set(question)
      fail((e as Error).message)
    } finally {
      busy('')
    }
  }
  function start(id?: string) {
    show(false)
    set('')
    fail('')
    inspect(undefined)
    nav('chat', c.id, id)
    field.current?.focus()
  }
  const isStar = (turn: string, chunk = '') =>
    stars.some((s) => s.turn_id === turn && s.chunk_id === chunk)
  const cited = side?.t.result.citations[side.i]
  const suggestions = samples(c)
  return (
    <div className="chatLayout">
      <section className="chat">
        <div className="spread chatTools">
          <div className="seg">
            <button
              title="仅依据已核对的课程原文"
              className={mode === 'strict' ? 'on' : ''}
              onClick={() => switchMode('strict')}
            >
              <ShieldCheck />
              严格知识库
            </button>
            <button
              title="允许未经课程资料验证的模型补充"
              className={mode === 'expand' ? 'on' : ''}
              onClick={() => switchMode('expand')}
            >
              <Lightbulb />
              知识拓展
            </button>
          </div>
          <div className="row smallGap">
            <button className="outlineBtn" title="历史对话" onClick={() => show(true)}>
              <History />
              <span>历史对话</span>
            </button>
            <button title="新建对话" className="primary" onClick={() => start()}>
              <Plus />
              <span>新建对话</span>
            </button>
          </div>
        </div>
        <div className="conversation">
          <div className="flow">
            {!active && !pending && (
              <div className="welcome">
                <img src="/mark.svg" width="54" />
                <h1>一起复习「{c.name}」</h1>
                <p>
                  {!c.documents
                    ? '上传课程资料，让回答有据可查。'
                    : mode === 'strict'
                      ? '只根据课程证据作答，资料不足时会明确说明。'
                      : '课程原文与模型补充将分开展示。'}
                </p>
                {!c.documents ? (
                  <button className="outlineBtn" onClick={() => nav('course')}>
                    <FileText />
                    上传资料
                  </button>
                ) : (
                  <div className="suggestions">
                    {suggestions.map((s) => (
                      <button key={s} onClick={() => submit(s)}>
                        <MessagesSquare />
                        {s}
                        <ArrowUpRight />
                      </button>
                    ))}
                    {!suggestions.length && (
                      <button onClick={() => nav('course')}>
                        <FileText />
                        查看本课的 {c.documents} 份资料
                        <ChevronRight />
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
            {active &&
              (turns.status ||
                turns.data?.map((t) => {
                  const a = t.result
                  if (t.course_id !== c.id) return null
                  return (
                    <div className="turn" key={t.id}>
                      <div className="user">{t.question}</div>
                      <div className="answer">
                        <div className="row">
                          <img src="/mark.svg" width="26" />
                          <b>知航</b>
                          <Status
                            value={
                              a.verification_status === 'incomplete' ? 'incomplete' : a.evidence_status
                            }
                          />
                          <small>{a.mode === 'strict' ? '严格知识库' : '知识拓展'}</small>
                        </div>
                        {a.error && <div className="warning">{a.error}</div>}
                        {a.mode === 'expand' && !!a.citations.length && <h4>课程资料支持的内容</h4>}
                        <MD text={a.answer} />
                        <div className="citations">
                          {a.citations.map((x, i) => (
                            <button key={i} title={x.file_name} onClick={() => inspect({ t, i })}>
                              <span>{i + 1}</span>
                              <span className="ellipsis">{x.file_name}</span> · {x.page_or_section}
                              <ChevronRight />
                            </button>
                          ))}
                        </div>
                        <div className="spread responseTools">
                          <div className="row smallGap">
                            <button
                              className="icon"
                              title="复制回答"
                              onClick={async () => {
                                await navigator.clipboard.writeText(a.answer)
                                notify('回答已复制')
                              }}
                            >
                              <Copy />
                            </button>
                            {[1, -1].map((v, i) => (
                              <button
                                key={v}
                                className={'icon ' + (v === t.feedback ? 'ink' : '')}
                                title={i ? '没有帮助' : '有帮助'}
                                onClick={async () => {
                                  await api(
                                    '/turns/' + t.id + '/feedback?value=' + (t.feedback === v ? 0 : v),
                                    'PUT',
                                  )
                                  turns.refresh()
                                }}
                              >
                                {i ? <ThumbsDown /> : <ThumbsUp />}
                              </button>
                            ))}
                            <button
                              className={'icon ' + (isStar(t.id) ? 'ink' : '')}
                              title={isStar(t.id) ? '取消收藏' : '收藏问答'}
                              onClick={() => review(t.id)}
                            >
                              <Bookmark fill={isStar(t.id) ? 'currentColor' : 'none'} />
                            </button>
                          </div>
                          <small>
                            检索 {a.retrieval_ms} ms · 生成与校验 {a.generation_ms} ms
                          </small>
                        </div>
                      </div>
                    </div>
                  )
                }))}
            {pending && (
              <>
                <div className="user">{pending}</div>
                <div className="row muted">
                  <LoaderCircle className="spin" />
                  正在检索课程并核验回答…
                </div>
              </>
            )}
            {error && <p className="danger">{error}</p>}
            <div ref={bottom} />
          </div>
        </div>
        <div className="composer">
          <div className="askBox">
            <textarea
              ref={field}
              rows={2}
              maxLength={800}
              value={q}
              onChange={(e) => set(e.target.value)}
              placeholder={'向「' + c.name + '」提问…'}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  void submit()
                }
              }}
            />
            <div className="spread">
              <small className="row">
                <BookOpen />
                {c.documents} 份资料 · {home.model}
              </small>
              <button
                className="primary send"
                title="发送问题"
                disabled={!q.trim() || !!pending}
                onClick={() => submit()}
              >
                <SendHorizontal />
              </button>
            </div>
          </div>
          <small>状态仅表示本次证据检查结果，不代表绝对正确。Shift + Enter 换行</small>
        </div>
      </section>
      {side && cited && (
        <aside className="evidence">
          <div className="spread">
            <h2>原文证据</h2>
            <button className="icon" title="收起原文" onClick={() => inspect(undefined)}>
              <X />
            </button>
          </div>
          <div className="row tabs">
            {side.t.result.citations.map((_, i) => (
              <button
                key={i}
                className={i === side.i ? 'on' : ''}
                onClick={() => inspect({ ...side, i })}
              >
                来源 {i + 1}
              </button>
            ))}
          </div>
          <h3>{cited.file_name}</h3>
          <p>
            {cited.page_or_section} · {cited.method === 'ocr' ? '包含 OCR，需核对' : '文本提取'}
          </p>
          <blockquote>
            <Quote />
            {cited.quote}
          </blockquote>
          <div className="row">
            <button className="outlineBtn" onClick={() => review(side.t.id, cited.chunk_id)}>
              <Bookmark />
              {isStar(side.t.id, cited.chunk_id) ? '已收藏' : '收藏证据'}
            </button>
            <a
              className="primary"
              href={original(cited.document_id, cited.page)}
              target="_blank"
              rel="noreferrer"
            >
              查看原件
              <ExternalLink />
            </a>
          </div>
          <h4>切片全文</h4>
          <pre>{cited.text}</pre>
          <button className="textBtn" onClick={() => source(cited.document_id, cited.page)}>
            查看解析详情 <ChevronRight />
          </button>
        </aside>
      )}
      {history && (
        <Modal close={() => show(false)} title="历史对话">
          {threads.status ||
            (!threads.data?.length ? (
              <Empty>还没有对话</Empty>
            ) : (
              threads.data.map((t) => (
                <div key={t.id} className="spread listItem">
                  <button className="grow" onClick={() => start(t.id)}>
                    {t.title}
                    <p>{format(t.updated_at)}</p>
                  </button>
                  <button
                    className="icon"
                    title="删除对话"
                    onClick={() => {
                      show(false)
                      remove('删除这段对话？', '同时删除对话的收藏与执行记录。', async () => {
                        await api('/threads/' + t.id, 'DELETE')
                        threads.refresh()
                        await refresh()
                        if (t.id === active) start()
                      })
                    }}
                  >
                    <Trash2 />
                  </button>
                </div>
              ))
            ))}
        </Modal>
      )}
    </div>
  )
}
export function Review() {
  const { home, c, active, stars, nav, refresh, remove, source } = useApp()
  const [course, filter] = useState(active === 'filtered' ? c?.id || '' : ''),
    [text, set] = useState(''),
    [state, select] = useState(-1)
  const results = stars.filter(
    (s) =>
      (!course || course === s.course_id) &&
      (state === -1 || state === s.mastered) &&
      (s.question + s.result.answer).toLowerCase().includes(text.toLowerCase()),
  )
  return (
    <div className="content">
      <div className="spread title">
        <h1>
          我的收藏 <small>{results.length}</small>
        </h1>
        <button className="primary" onClick={() => nav('chat')}>
          进入问答
          <ArrowUpRight />
        </button>
      </div>
      <div className="filters">
        <div className="seg">
          {['全部', '待复习', '已掌握'].map((v, i) => (
            <button key={v} className={state === i - 1 ? 'on' : ''} onClick={() => select(i - 1)}>
              {v}
            </button>
          ))}
        </div>
        <select value={course} onChange={(e) => filter(e.target.value)} aria-label="筛选课程">
          <option value="">全部课程</option>
          {home.courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <label className="search">
          <Search />
          <input placeholder="搜索收藏内容" value={text} onChange={(e) => set(e.target.value)} />
        </label>
      </div>
      <p>掌握状态由你手动标记，仅用于整理复习内容。</p>
      {!results.length && (
        <Empty>
          {stars.length ? '没有匹配的收藏' : '在智能问答中收藏回答或原文证据，就能在这里复习。'}
        </Empty>
      )}
      {results.map((s) => {
        const cites = s.result.citations.filter((x) => !s.chunk_id || s.chunk_id === x.chunk_id)
        return (
          <article className="box review" key={s.id}>
            <div className="spread">
              <small>
                {home.courses.find((c) => c.id === s.course_id)?.name} ·{' '}
                {s.chunk_id ? '原文证据' : '问答'} · {format(s.created_at)}
              </small>
              <button
                className="icon"
                title="删除收藏"
                onClick={() =>
                  remove('移除这条收藏？', '原始对话会保留。', async () => {
                    await api('/stars/' + s.id, 'DELETE')
                    await refresh()
                  })
                }
              >
                <Trash2 />
              </button>
            </div>
            <h3>{s.question}</h3>
            <MD text={s.chunk_id ? cites[0]?.quote : s.result.answer} />
            <div className="citations">
              {cites.map((x, i) => (
                <button key={i} onClick={() => source(x.document_id, x.page)}>
                  <FileText />
                  <span className="ellipsis">{x.file_name}</span> · {x.page_or_section}
                </button>
              ))}
            </div>
            <div className="spread">
              <button className="textBtn" onClick={() => nav('chat', s.course_id, s.thread_id)}>
                回到对话 <ArrowUpRight />
              </button>
              <button
                className={'outlineBtn ' + (s.mastered ? 'green' : '')}
                onClick={async () => {
                  await api('/stars/' + s.id + '?mastered=' + !s.mastered, 'PUT')
                  await refresh()
                }}
              >
                {s.mastered ? '已掌握 · 设为待复习' : '待复习 · 标记已掌握'}
              </button>
            </div>
          </article>
        )
      })}
    </div>
  )
}
