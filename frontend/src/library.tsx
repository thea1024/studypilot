import { useEffect, useRef, useState } from 'react'
import {
  BookOpen,
  ChevronRight,
  ArrowRight,
  Plus,
  FileText,
  Files,
  MessageCircle,
  Bookmark,
  CalendarDays,
  MoreHorizontal,
  Pencil,
  Trash2,
  UploadCloud,
  RefreshCw,
  ExternalLink,
  Eye,
  ArrowUpRight,
  Check,
  Clock3,
  LoaderCircle,
  MessagesSquare,
  LibraryBig,
} from 'lucide-react'
import * as Menu from '@radix-ui/react-dropdown-menu'
import { Sky, Cover } from './art'
import { api, Course, Doc, Modal, useApp, useGet, day, format, Empty, original } from './shared'

function Cards({ limit }: { limit?: number }) {
  const { home, nav, edit, remove, refresh } = useApp()
  return (
    <div className="cards">
      {home.courses.slice(0, limit).map((c) => (
        <article key={c.id} className="courseCard box">
          <button className="courseMain" onClick={() => nav('course', c.id)}>
            <Cover color={c.cover_color} />
            <div className="cardText">
              <h3 className="ellipsis">
                {c.name}
                {!!c.demo && <small className="tag">演示</small>}
              </h3>
              <p>{c.description || '还没有课程简介'}</p>
              <div className="meta">
                <span>
                  <Files />
                  {c.documents} 份资料
                </span>
                <span>
                  <Clock3 />
                  {day(c.updated_at)}更新
                </span>
              </div>
              {c.exam_date && <small className="exam">考试 · {c.exam_date}</small>}
            </div>
          </button>
          <Menu.Root>
            <Menu.Trigger className="more icon" title="课程操作">
              <MoreHorizontal />
            </Menu.Trigger>
            <Menu.Portal>
              <Menu.Content className="menu" align="end">
                <Menu.Item onSelect={() => nav('chat', c.id)}>
                  <MessageCircle />
                  进入问答
                </Menu.Item>
                <Menu.Item onSelect={() => edit(c)}>
                  <Pencil />
                  编辑课程
                </Menu.Item>
                <Menu.Item
                  className="danger"
                  onSelect={() =>
                    remove(
                      '删除「' + c.name + '」？',
                      '所有文档、索引、问答、收藏、追踪及评测记录都将删除，无法撤销。',
                      async () => {
                        await api('/courses/' + c.id, 'DELETE')
                        await refresh()
                        nav('courses', '')
                      },
                    )
                  }
                >
                  <Trash2 />
                  删除课程
                </Menu.Item>
              </Menu.Content>
            </Menu.Portal>
          </Menu.Root>
        </article>
      ))}
      {!home.courses.length && (
        <button className="empty add box" onClick={() => edit()}>
          <Plus />
          创建第一门课程
        </button>
      )}
    </div>
  )
}
export function Courses() {
  const { edit, home } = useApp()
  return (
    <div className="content">
      <div className="spread title">
        <h1>
          我的课程 <small>{home.courses.length}</small>
        </h1>
        <button className="primary" onClick={() => edit()}>
          <Plus />
          新建课程
        </button>
      </div>
      <Cards />
    </div>
  )
}
export function Dashboard() {
  const { home, nav, edit, c } = useApp()
  const now = new Date(),
    hr = now.getHours(),
    last = home.recent.find((t) => t.course_id === c?.id)
  const stats = [
    ['课程总数', home.courses.length, LibraryBig, 'violet'],
    ['已上传资料', home.courses.reduce((n, c) => n + c.documents, 0), Files, 'blue'],
    ['历史问答', home.courses.reduce((n, c) => n + c.turns, 0), MessagesSquare, 'mint'],
    ['我的收藏', home.courses.reduce((n, c) => n + c.stars, 0), Bookmark, 'orange'],
  ] as const
  return (
    <div className="content dashboard">
      <section className="hero">
        <Sky />
        <div className="heroText">
          <div className="date">
            <CalendarDays />
            {now.toLocaleDateString('zh-CN', {
              year: 'numeric',
              month: 'long',
              day: 'numeric',
              weekday: 'long',
            })}
          </div>
          <h1>
            {hr < 6 ? '夜深了' : hr < 12 ? '上午好' : hr < 18 ? '下午好' : '晚上好'}，今天想学点什么？
          </h1>
          <div className="row">
            {c && (
              <button className="primary" onClick={() => nav('chat', c.id, last?.thread_id)}>
                继续学习 <ArrowRight />
              </button>
            )}
            <button className="whiteBtn" onClick={() => edit()}>
              <Plus />
              新建课程
            </button>
          </div>
        </div>
      </section>
      <section className="stats box">
        {stats.map(([label, n, Icon, color]) => (
          <div key={label}>
            <i className={'tile ' + color}>
              <Icon />
            </i>
            <div>
              <span>{label}</span>
              <b>{n}</b>
            </div>
          </div>
        ))}
      </section>
      <div className="spread section">
        <h2>我的课程</h2>
        <button className="textBtn" onClick={() => nav('courses')}>
          全部课程 <ChevronRight />
        </button>
      </div>
      <Cards limit={3} />
      <div className="spread section">
        <h2>最近学习</h2>
        {last && (
          <button onClick={() => nav('chat', last.course_id, last.thread_id)} className="textBtn">
            继续问答 <ChevronRight />
          </button>
        )}
      </div>
      <div className="box recent">
        {home.recent.slice(0, 4).map((t) => (
          <button key={t.id} onClick={() => nav('chat', t.course_id, t.thread_id)}>
            <i className="tile violet">
              <MessageCircle />
            </i>
            <span className="ellipsis">{t.question}</span>
            <small>{home.courses.find((x) => x.id === t.course_id)?.name}</small>
            <time>{format(t.created_at)}</time>
            <ArrowUpRight />
          </button>
        ))}
        {!home.recent.length &&
          home.courses
            .filter((c) => c.documents)
            .slice(0, 3)
            .map((c) => (
              <button key={c.id} onClick={() => nav('course', c.id)}>
                <i className="tile violet">
                  <BookOpen />
                </i>
                <span className="ellipsis">{c.name}</span>
                <small>资料更新 · {c.documents} 份</small>
                <time>{format(c.updated_at)}</time>
                <ArrowUpRight />
              </button>
            ))}
        {!home.recent.length && !home.courses.some((c) => c.documents > 0) && (
          <Empty>上传资料或提问后，可以在这里继续学习</Empty>
        )}
      </div>
    </div>
  )
}
export function CourseForm({ course, close }: { course?: Course; close: () => void }) {
  const { refresh, nav, notify } = useApp()
  const [color, set] = useState(course?.cover_color || '#7660cd')
  return (
    <Modal close={close} title={course ? '编辑课程' : '新建课程'}>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          const values = Object.fromEntries(new FormData(e.currentTarget))
          const c = await api<Course>(
            course ? '/courses/' + course.id : '/courses',
            course ? 'PUT' : 'POST',
            { ...values, cover_color: color, exam_date: values.exam_date || null },
          )
          await refresh()
          close()
          nav('course', c.id)
          notify(course ? '课程已更新' : '课程已创建')
        }}
      >
        <label>
          课程名称
          <input
            name="name"
            required
            maxLength={64}
            defaultValue={course?.name}
            placeholder="例如，概率论与数理统计"
          />
        </label>
        <label>
          简介
          <textarea
            name="description"
            rows={3}
            maxLength={400}
            defaultValue={course?.description}
            placeholder="简要记录课程内容或学习目标"
          />
        </label>
        <label>
          考试日期（可选）
          <input type="date" name="exam_date" defaultValue={course?.exam_date || ''} />
        </label>
        <div>
          封面颜色
          <div className="row colors">
            {['#7660cd', '#318d82', '#d99145', '#5382c2', '#c66588', '#64718c'].map((v) => (
              <button
                type="button"
                aria-label={v}
                style={{ background: v }}
                key={v}
                onClick={() => set(v)}
              >
                {v === color && <Check />}
              </button>
            ))}
          </div>
        </div>
        <div className="actions">
          <button type="button" className="outlineBtn" onClick={close}>
            取消
          </button>
          <button className="primary">{course ? '保存修改' : '创建课程'}</button>
        </div>
      </form>
    </Modal>
  )
}
const labels: Record<string, string> = {
  pending: '等待解析',
  parsing: '正在解析',
  chunking: '正在切片',
  embedding: '正在索引',
  ready: '已就绪',
  failed: '失败',
}
export function Library() {
  const { home, c: current, nav, edit, remove, notify, refresh, source } = useApp(),
    c = current!
  const list = useGet<Doc[]>('/courses/' + c.id + '/documents')
  const input = useRef<HTMLInputElement>(null)
  const [category, choose] = useState('课程讲义'),
    [busy, working] = useState(''),
    [errors, bad] = useState<string[]>([])
  const pending = list.data?.some((d) => !['ready', 'failed'].includes(d.status))
  useEffect(() => {
    if (!pending) return
    const i = setInterval(list.refresh, 1100)
    return () => clearInterval(i)
  }, [pending])
  useEffect(() => {
    if (pending === false) void refresh()
  }, [pending])
  async function upload(all: File[]) {
    const failures: string[] = []
    bad([])
    for (const [idx, file] of all.entries()) {
      working('上传 ' + (idx + 1) + ' / ' + all.length)
      const form = new FormData()
      form.append('file', file)
      form.append('source_type', category)
      try {
        await api('/courses/' + c.id + '/documents', 'POST', form)
      } catch (e) {
        failures.push(file.name + ' · ' + (e as Error).message)
      }
      list.refresh()
    }
    working('')
    bad(failures)
    await refresh()
    if (failures.length < all.length) notify('已提交解析')
  }
  return (
    <div className="content">
      <button className="textBtn" onClick={() => nav('courses')}>
        课程中心 <ChevronRight />
      </button>
      <div className="spread title">
        <h1>
          {c.name}{' '}
          <button className="icon" title="编辑课程" onClick={() => edit(c)}>
            <Pencil />
          </button>
        </h1>
        <button className="primary" onClick={() => nav('chat')}>
          <MessagesSquare />
          开始问答
        </button>
      </div>
      <p>{c.description}</p>
      <section
        className="upload"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault()
          if (!busy) void upload(Array.from(e.dataTransfer.files))
        }}
      >
        <i className="tile violet">
          <UploadCloud />
        </i>
        <div>
          <h3>上传或拖入课程资料</h3>
          <p>PDF、PPTX、DOCX、TXT、Markdown · 单个文件不超过 32 MB</p>
        </div>
        <select aria-label="资料类型" value={category} onChange={(e) => choose(e.target.value)}>
          {['教材', '课程讲义', '课堂笔记', '平时作业', '往年试卷', '考试范围', '其他资料'].map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <input
          type="file"
          hidden
          multiple
          accept=".pdf,.pptx,.docx,.txt,.md,.markdown"
          ref={input}
          onChange={(e) => {
            void upload(Array.from(e.target.files || []))
            e.target.value = ''
          }}
        />
        <button disabled={!!busy} className="outlineBtn" onClick={() => input.current?.click()}>
          {busy || '选择文件'}
        </button>
      </section>
      {errors.map((s) => (
        <p className="danger" key={s}>
          {s}
        </p>
      ))}
      <div className="spread section">
        <h2>
          课程资料 <small>{list.data?.length}</small>
        </h2>
        <button className="textBtn" onClick={list.refresh}>
          <RefreshCw />
          刷新
        </button>
      </div>
      {list.status || (
        <div className="box docs">
          {!list.data?.length ? (
            <Empty>还没有课程资料，上传后即可开始提问。</Empty>
          ) : (
            list.data.map((d) => (
              <div className="docRow" key={d.id}>
                <i className={'tile ' + (d.file_name.toLowerCase().endsWith('pdf') ? 'rose' : 'violet')}>
                  <FileText />
                </i>
                <div className="grow">
                  <button className="ellipsis" onClick={() => source(d.id)}>
                    {d.file_name}
                  </button>
                  <p>
                    {d.source_type} · {(d.size / 1024 / 1024).toFixed(2)} MB · {d.locations}{' '}
                    {d.file_name.toLowerCase().endsWith('.pdf')
                      ? '页'
                      : d.file_name.toLowerCase().endsWith('.pptx')
                        ? '张幻灯片'
                        : '个段落或表格'}{' '}
                    · {d.chunks} 个切片
                  </p>
                  {d.status === 'ready' && d.model !== home.encoder && (
                    <p className="danger">向量模型变化，请重新解析</p>
                  )}
                  {d.error && <span className="danger">{d.error}</span>}
                  {!!d.warnings.length && (
                    <button className="note" onClick={() => source(d.id)}>
                      有解析限制，查看详情
                    </button>
                  )}
                </div>
                <span className={'status ' + (d.status === 'ready' ? 'sufficient' : '')}>
                  {!['ready', 'failed'].includes(d.status) && <LoaderCircle className="spin" />}
                  {labels[d.status]}
                </span>
                <div className="row smallGap">
                  <a
                    className="icon"
                    href={original(d.id)}
                    title="打开原件"
                    target="_blank"
                    rel="noreferrer"
                  >
                    <ExternalLink />
                  </a>
                  <button className="icon" title="查看解析文本" onClick={() => source(d.id)}>
                    <Eye />
                  </button>
                  <button
                    className="icon"
                    disabled={!['ready', 'failed'].includes(d.status)}
                    title="重新解析或重试"
                    onClick={async () => {
                      await api('/documents/' + d.id + '/retry', 'POST')
                      list.refresh()
                      notify('已提交重新解析')
                    }}
                  >
                    <RefreshCw />
                  </button>
                  <button
                    className="icon"
                    title="删除文件"
                    onClick={() =>
                      remove(
                        '删除这份资料？',
                        '会删除文件、全部索引版本、检索过该文件的问答及相关收藏，并清除本课程实验记录。',
                        async () => {
                          await api('/documents/' + d.id, 'DELETE')
                          list.refresh()
                          await refresh()
                        },
                      )
                    }
                  >
                    <Trash2 />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}
export function DocumentView({ id, close, page }: { id: string; close: () => void; page?: number }) {
  const { data: d, status } = useGet<Doc>('/documents/' + id)
  const [filter, set] = useState('')
  return (
    <Modal close={close} wide title={d?.file_name || '查看资料'}>
      {status || (
        <>
          <div className="spread">
            <input placeholder="搜索解析文本" value={filter} onChange={(e) => set(e.target.value)} />
            <a className="outlineBtn" href={original(id, page)} target="_blank" rel="noreferrer">
              <ExternalLink />
              查看原件
            </a>
          </div>
          {d?.warnings.length ? <div className="warning">{d.warnings.join(' ')}</div> : null}
          {d?.units
            ?.filter((u) => u.raw_text.toLowerCase().includes(filter.toLowerCase()))
            .sort(
              (a, b) =>
                Number(b.page_or_section === '第 ' + page + ' 页') -
                Number(a.page_or_section === '第 ' + page + ' 页'),
            )
            .map((u) => (
              <div key={u.page_or_section} className="unit">
                <b>
                  {u.page_or_section} {u.method === 'ocr' ? ' · OCR' : ''}
                </b>
                <pre>{u.raw_text || '此页没有可读取文字'}</pre>
              </div>
            ))}
          {!d?.units?.length && <Empty>{d?.error || '尚无已解析文本'}</Empty>}
        </>
      )}
    </Modal>
  )
}
