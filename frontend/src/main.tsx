import { useState, useEffect, lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import {
  LayoutDashboard,
  LibraryBig,
  MessagesSquare,
  Bookmark,
  FlaskConical,
  PanelLeft,
  HelpCircle,
  Plus,
  X,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  BookOpen,
  Settings2,
  ChevronDown,
} from 'lucide-react'
import { CTX, api, Loading, ErrorBox, Modal, Course, Home, Star } from './shared'
import { Courses, Dashboard, CourseForm, DocumentView, Library } from './library'
const Chat = lazy(() => import('./chat').then((module) => ({ default: module.Chat })))
const Review = lazy(() => import('./chat').then((module) => ({ default: module.Review })))
import './style.css'

const Lab = lazy(() => import('./lab'))
const pages = [
  ['home', '首页', LayoutDashboard],
  ['courses', '课程中心', LibraryBig],
  ['chat', '智能问答', MessagesSquare],
  ['review', '复习中心', Bookmark],
  ['lab', 'RAG 实验室', FlaskConical],
] as const
type Confirm = { title: string; detail: string; cb: () => Promise<void> }
function App() {
  const [home, set] = useState<Home>(),
    [stars, starSet] = useState<Star[]>([]),
    [error, fail] = useState('')
  const [hash, change] = useState(location.hash),
    [dialog, open] = useState<{
      form?: Course
      doc?: string
      page?: number
      confirm?: Confirm
      help?: boolean
    }>()
  const [compact, toggle] = useState(false),
    [toast, message] = useState<{ text: string; bad: boolean }>()
  const [page, cid, target] = hash.slice(1).split('/')
  const current = page || 'home'
  const c =
    home?.courses.find((c) => c.id === (cid || localStorage.getItem('course'))) || home?.courses[0]
  const nav = (page: string, id = c?.id || '', detail = '') => {
    location.hash = [page, id, detail].join('/')
    if (id) localStorage.setItem('course', id)
    if (innerWidth < 801) toggle(false)
  }
  async function refresh() {
    try {
      const [a, b] = await Promise.all([api<Home>('/home'), api<Star[]>('/stars')])
      set(a)
      starSet(b)
      fail('')
    } catch (e) {
      fail((e as Error).message)
    }
  }
  function notify(text: string, bad = false) {
    message({ text, bad })
  }
  useEffect(() => {
    void refresh()
    const listener = () => {
      change(location.hash)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', listener)
    return () => window.removeEventListener('hashchange', listener)
  }, [])
  useEffect(() => {
    const t = setTimeout(() => message(undefined), 3700)
    return () => clearTimeout(t)
  }, [toast])
  useEffect(() => {
    const onerror = (e: PromiseRejectionEvent) => {
      notify(e.reason?.message || '操作失败', true)
      e.preventDefault()
    }
    window.addEventListener('unhandledrejection', onerror)
    return () => window.removeEventListener('unhandledrejection', onerror)
  }, [])
  if (error) return <ErrorBox message={error} retry={refresh} />
  if (!home) return <Loading />
  const close = () => open(undefined)
  const edit = (form?: Course) => open({ form })
  const source = (doc: string, page?: number) => open({ doc, page })
  const review = async (turn: string, chunk = '') => {
    const star = stars.find((s) => s.turn_id === turn && s.chunk_id === chunk)
    if (star) await api('/stars/' + star.id, 'DELETE')
    else await api('/stars/' + turn + '?chunk_id=' + chunk, 'POST')
    await refresh()
    notify(star ? '已移除收藏' : '已收藏到复习中心')
  }
  const name = pages.find((p) => p[0] === current)?.[1] || '课程中心'
  return (
    <CTX.Provider
      value={{
        home,
        c,
        nav,
        active: target,
        refresh,
        notify,
        edit,
        source,
        stars,
        review,
        remove: (title, detail, cb) => open({ confirm: { title, detail, cb } }),
      }}
    >
      <div className={'app ' + (compact ? 'compact' : '')}>
        <div className="scrim" onClick={() => toggle(false)} />
        <aside className="sidebar">
          <button className="brand" onClick={() => nav('home')}>
            <img width="34" src="/mark.svg" />
            StudyPilot <small>知航</small>
          </button>
          <nav>
            {pages.slice(0, 4).map(([id, label, Icon]) => (
              <button
                key={id}
                className={
                  'nav ' +
                  (id === current || (id === 'courses' && current === 'course') ? 'selected' : '')
                }
                onClick={() => nav(id)}
              >
                <Icon />
                {label}
              </button>
            ))}
          </nav>
          <div className="sideCourses">
            <div className="spread">
              <span>我的课程</span>
              <button className="icon" aria-label="新建课程" onClick={() => edit()}>
                <Plus />
              </button>
            </div>
            {home.courses.map((v) => (
              <button
                key={v.id}
                title={v.name}
                className={'nav ' + (current === 'course' && v.id === c?.id ? 'selected' : '')}
                onClick={() => nav('course', v.id)}
              >
                <i className="dot" style={{ background: v.cover_color }} />
                <span className="ellipsis">{v.name}</span>
              </button>
            ))}
          </div>
          <div className="sideBottom">
            <button className={'nav ' + (current === 'lab' ? 'selected' : '')} onClick={() => nav('lab')}>
              <FlaskConical />
              RAG 实验室
            </button>

            <button className="nav" onClick={() => open({ help: true })}>
              <HelpCircle />
              使用帮助
            </button>
            <button className="profile" onClick={() => open({ help: true })}>
              <span className="avatar">知</span>
              <span>
                本地学习者<small>{home.external ? '已配置外部模型' : '本地工作空间'}</small>
              </span>
              <Settings2 />
            </button>
          </div>
        </aside>
        <main>
          <header>
            <div className="row">
              <button className="icon" title="收起或展开导航" onClick={() => toggle(!compact)}>
                <PanelLeft />
              </button>
              <i className="divider" />
              <strong>{name}</strong>
            </div>
            <div className="row">
              <button className="model" onClick={() => open({ help: true })}>
                <span className="dot" />
                {home.external ? '外部模型' : home.provider === 'extract' ? '本地摘录' : '本地模型'}
              </button>
              {c && (
                <label className="selector">
                  <BookOpen />
                  <span className="ellipsis">{c.name}</span>
                  <ChevronDown />
                  <select
                    aria-label="当前课程"
                    value={c.id}
                    onChange={(e) => nav(current, e.target.value, current === 'review' ? 'filtered' : '')}
                  >
                    {home.courses.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
          </header>
          {home.external && (
            <div className="warning">
              已配置外部供应商。问答、上传索引和实验可能发送必要的课程文本，请确认已获授权。
            </div>
          )}
          <Suspense fallback={<Loading />}>
            {current === 'home' ? (
              <Dashboard />
            ) : current === 'courses' ? (
              <Courses />
            ) : current === 'review' ? (
              <Review key={hash} />
            ) : !c ? (
              <Courses />
            ) : current === 'chat' ? (
              <Chat key={c.id} />
            ) : current === 'lab' ? (
              <Lab key={c.id} />
            ) : (
              <Library key={c.id} />
            )}
          </Suspense>
        </main>
      </div>
      {dialog &&
        (dialog.help ? (
          <Modal title="工作空间与使用帮助" close={close}>
            <div className="stack">
              <h3 className="row">
                <ShieldCheck />
                模型与隐私
              </h3>
              <p>
                生成方式 · {home.model}
                <br />
                向量索引 · {home.encoder}
              </p>
              <p>
                资料和对话保存在本地。通过根目录 .env
                启用外部服务后，模型供应商可能收到问题、相关文本和用于索引的资料。切换向量模型后请重新解析旧资料。
              </p>
              <h3>如何开始复习</h3>
              <p>
                在课程中心上传讲义，等待索引就绪。打开智能问答，点击证据核对原文。收藏问答或片段后，可以在复习中心标记掌握状态。
              </p>
              <p>
                严格模式只整理可核对的摘录及有限推导。拓展模式会标明未经课程资料验证的补充。检查结果不代表绝对正确，尤其请核对公式与
                OCR。
              </p>
              <button className="primary" onClick={close}>
                知道了
              </button>
            </div>
          </Modal>
        ) : dialog.doc ? (
          <DocumentView id={dialog.doc} page={dialog.page} close={close} />
        ) : dialog.confirm ? (
          <Modal close={close} title={dialog.confirm.title}>
            <p>{dialog.confirm.detail}</p>
            <div className="actions">
              <button className="outlineBtn" onClick={close}>
                取消
              </button>
              <button
                className="dangerBtn"
                onClick={async () => {
                  await dialog.confirm!.cb()
                  close()
                  notify('已删除')
                }}
              >
                确认删除
              </button>
            </div>
          </Modal>
        ) : (
          <CourseForm course={dialog.form} close={close} />
        ))}
      {toast && (
        <div role="status" className={'toast ' + (toast.bad ? 'danger' : '')}>
          {toast.bad ? <AlertCircle /> : <CheckCircle2 />}
          {toast.text}
          <button onClick={() => message(undefined)}>
            <X />
          </button>
        </div>
      )}
    </CTX.Provider>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
