import React, { useContext, createContext, useState, useEffect } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { X, LoaderCircle, AlertCircle, CheckCircle2, Inbox } from 'lucide-react'

export type Course = {
  id: string
  name: string
  cover_color: string
  description: string
  exam_date: string | null
  created_at: string
  updated_at: string
  documents: number
  stars: number
  turns: number
  demo: number
}
export type Recent = {
  id: string
  course_id: string
  thread_id: string
  created_at: string
  question: string
}
export type Home = {
  courses: Course[]
  recent: Recent[]
  model: string
  encoder: string
  external: boolean
  provider: string
}
export type Doc = {
  id: string
  course_id: string
  file_name: string
  source_type: string
  status: string
  chunks: number
  locations: number
  error: string
  warnings: string[]
  size: number
  model: string
  updated_at: string
  units?: { page_or_section: string; raw_text: string; method: string }[]
}
export type Cite = {
  file_name: string
  document_id: string
  page: number
  page_or_section: string
  quote: string
  text: string
  chunk_id: string
  method: string
}
export type Answer = {
  answer: string
  mode: string
  query: string
  citations: Cite[]
  refusal_reason: string
  trace_id: string
  evidence_status: string
  verification_status: string
  error: string
  model: string
  retrieval_ms: number
  generation_ms: number
  external_knowledge_sections: string[]
}
export type Turn = Recent & { result: Answer; feedback: number }
export type Star = Turn & { turn_id: string; chunk_id: string; mastered: number }
export type Nav = (page: string, id?: string, target?: string) => void
export const CTX = createContext<{
  home: Home
  c?: Course
  nav: Nav
  active: string
  refresh: () => Promise<void>
  notify: (text: string, bad?: boolean) => void
  edit: (c?: Course) => void
  stars: Star[]
  remove: (title: string, detail: string, cb: () => Promise<void>) => void
  review: (t: string, k?: string) => Promise<void>
  source: (id: string, page?: number) => void
}>(null!)
export function useApp() {
  return useContext(CTX)
}
export async function api<T = void>(url: string, method = 'GET', value?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch('/api' + url, {
      method,
      headers: value instanceof FormData ? {} : { 'Content-Type': 'application/json' },
      body: value instanceof FormData ? value : JSON.stringify(value),
    })
  } catch {
    throw Error('无法连接服务，请检查本地网络与后端。')
  }
  const data = await r.json().catch(() => null)
  if (!r.ok || data === null) throw Error(data?.detail || '服务暂时不可用，请重试')
  return data
}
export function day(s: string) {
  return new Date(s).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}
export function format(s: string) {
  return new Date(s).toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
export function useGet<T>(url: string) {
  const [data, set] = useState<T>(),
    [error, fail] = useState('')
  const [rev, rerun] = useState(0)
  useEffect(() => {
    let ok = true
    fail('')
    if (!url) {
      set(undefined)
      return
    }
    api<T>(url)
      .then((x) => {
        if (ok) set(x)
      })
      .catch((e) => {
        if (ok) fail(e.message)
      })
    return () => {
      ok = false
    }
  }, [url, rev])
  return {
    data,
    set,
    refresh: () => rerun((v) => v + 1),
    status: error ? (
      <ErrorBox message={error} retry={() => rerun((v) => v + 1)} />
    ) : data === undefined && url ? (
      <Loading />
    ) : null,
  }
}
export function Loading() {
  return (
    <div className="center">
      <LoaderCircle className="spin" />
      正在加载…
    </div>
  )
}
export function ErrorBox({ message, retry }: { message: string; retry: () => void }) {
  return (
    <div className="center danger">
      <AlertCircle />
      {message}
      <button className="outlineBtn" onClick={retry}>
        重试
      </button>
    </div>
  )
}
export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="empty">
      <Inbox size={30} />
      {children}
    </div>
  )
}
export function Modal({
  title,
  close,
  children,
  wide = false,
}: {
  title: string
  close: () => void
  children: React.ReactNode
  wide?: boolean
}) {
  return (
    <Dialog.Root open onOpenChange={(open) => !open && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content aria-describedby={undefined} className={'modal ' + (wide ? 'wide' : '')}>
          <div className="spread">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close className="icon" aria-label="关闭">
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
export const states: Record<string, string> = {
  sufficient: '有证据支持',
  partial: '部分证据支持',
  insufficient: '证据不足',
  conflicting: '资料存在冲突',
  incomplete: '校验未完成',
}
export function Status({ value }: { value: string }) {
  return (
    <span className={'status ' + value}>
      {value === 'sufficient' ? <CheckCircle2 /> : <AlertCircle />}
      {states[value] || value}
    </span>
  )
}
export function original(id: string, page?: number) {
  return '/api/documents/' + id + '/original' + (page ? '#page=' + page : '')
}
export const samples = (c?: Course) =>
  c?.name.includes('人工智能')
    ? [
        '前馈神经网络中信息是如何传递的？',
        '循环神经网络的隐藏层输入包含什么？',
        'Transformer 为什么 Q 和 K 使用不同的权重矩阵？',
      ]
    : c?.name.includes('最优化')
      ? ['拟牛顿方法如何减少计算量？', '什么是可行域？', '期末考试占总成绩的比例是多少？']
      : c?.demo
        ? ['精确率如何计算？', '召回率的分母是什么？', '什么是词频？']
        : []
