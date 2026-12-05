import { useEffect, useState } from 'react'
import './App.css'

const DISCLAIMER = 'AI 初稿，仅供参考，请以原文和专业判断为准。'

// D6: API 前缀。实际采用的方案是「后端同源托管前端」——桌面壳把窗口直接指向
// http://127.0.0.1:<port>/，页面和 /api 都由同一个 FastAPI 进程发出，所以
// 默认空前缀就够了（见 backend/main.py 的 _mount_web 与 main.rs）。
//   - 浏览器 / 开发：空串，走 vite 代理，行为不变
//   - 构建到别处：设 VITE_API_BASE
// D12: 已删除未实现的 window.__KANBUN_API_BASE__ 预留分支（Rust 侧从未注入，
// 见 REPORT_DAY6.md §7.2；保留会让人以为桌面壳在用这条路径）。
function apiBase(): string {
  return (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? ''
}

const API = apiBase()

// udkanbun 的返り点合字（U+3191–U+319F）→ 通用写法
const KAERITEN_MAP: Record<string, string> = {
  '㆑': 'レ',
  '㆒': '一', '㆓': '二', '㆔': '三', '㆕': '四',
  '㆖': '上', '㆗': '中', '㆘': '下',
  '㆙': '甲', '㆚': '乙', '㆛': '丙', '㆜': '丁',
  '㆝': '天', '㆞': '地', '㆟': '人',
}
interface KaeritenChar { base: string; rt: string }

// 把 raw 返り点文本（含合字）解析成 [字, 返り点] 序列。合字紧跟在字后面，无歧义。
function parseKaeriten(line: string): KaeritenChar[] {
  const out: KaeritenChar[] = []
  let i = 0
  while (i < line.length) {
    const ch = line[i]
    if (KAERITEN_MAP[ch] !== undefined) {
      i += 1
      continue
    }
    let j = i + 1
    let rt = ''
    while (j < line.length && KAERITEN_MAP[line[j]] !== undefined) {
      rt += KAERITEN_MAP[line[j]]
      j += 1
    }
    out.push({ base: ch, rt })
    i = j
  }
  return out
}

function KaeritenLine({ line }: { line: string }) {
  const chars = parseKaeriten(line)
  return (
    <div className="vcol">
      {chars.map((c, idx) =>
        c.rt ? (
          <ruby key={idx}>{c.base}<rt>{c.rt}</rt></ruby>
        ) : (
          <ruby key={idx}>{c.base}<rt></rt></ruby>
        ),
      )}
    </div>
  )
}

const VERTICAL_COLUMN_SIZE = 14
const VERTICAL_BLOCK_COLUMNS = 5

function verticalBlocks(text: string): string[][] {
  const columns = text.replace(/\r/g, '').split('\n').filter((line) => line.trim() !== '')
    .flatMap((line) => {
      const chars = Array.from(line)
      const tokens: string[] = []
      for (const ch of chars) {
        if (KAERITEN_MAP[ch] !== undefined && tokens.length > 0) {
          tokens[tokens.length - 1] += ch
        } else {
          tokens.push(ch)
        }
      }
      const parts: string[] = []
      for (let i = 0; i < tokens.length; i += VERTICAL_COLUMN_SIZE) {
        parts.push(tokens.slice(i, i + VERTICAL_COLUMN_SIZE).join(''))
      }
      return parts
    })
  const blocks: string[][] = []
  for (let i = 0; i < columns.length; i += VERTICAL_BLOCK_COLUMNS) {
    blocks.push(columns.slice(i, i + VERTICAL_BLOCK_COLUMNS))
  }
  return blocks
}

function VerticalKaeriten({ raw }: { raw: string }) {
  const blocks = verticalBlocks(raw)
  return (
    <div className="vertical-stack">
      {blocks.map((cols, blockIdx) => (
        <div className="vertical" key={blockIdx}>
          {cols.map((line, i) => <KaeritenLine key={i} line={line} />)}
        </div>
      ))}
    </div>
  )
}

function VerticalPlain({ text }: { text: string }) {
  const blocks = verticalBlocks(text)
  return (
    <div className="vertical-stack">
      {blocks.map((cols, blockIdx) => (
        <div className="vertical" key={blockIdx}>
          {cols.map((line, i) => <div key={i} className="vcol">{line}</div>)}
        </div>
      ))}
    </div>
  )
}

interface KundokuResult {
  hakubun: string
  kaeriten_text: string
  kaeriten_text_raw?: string
  kakikudashi: string
  modern: string
  glossary: { word: string; reading?: string; meaning?: string }[]
  text_type?: string
  note?: string
  request_id?: number
  error?: string
}

interface OcrResult {
  hakubun: string
  status: string
  note?: string
  line_count?: number
}

// D7: 批量 OCR 作业的进度快照（GET /api/ocr/batch/<job_id>）
interface BatchProgress {
  job_id: string
  status: 'queued' | 'loading' | 'running' | 'done' | 'error' | 'cancelled'
  total: number
  done: number
  percent: number
  current_file: string
  phase: 'detect' | 'recognize' | ''
  phase_done: number
  phase_total: number
  elapsed_sec: number
  results: { file: string; hakubun?: string; status: string; line_count?: number; elapsed_sec?: number }[]
  error: string
}

const PHASE_LABEL: Record<string, string> = {
  '': '准备中',
  detect: '检测行框',
  recognize: '识别文字',
}

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  loading: '加载模型（首次约 10–50 秒）',
  running: '识别中',
  done: '已完成',
  error: '失败',
  cancelled: '已取消',
}

// N154: 整本導入（NDL PID → 進度 → 按頁結果 → 整本 EPUB）
// 輪詢形態完全照抄入口 C（runBatchOcr/pollBatch）：同一 1s 間隔、同一取消語義。
interface BookImportProgress {
  job_id: string
  status: 'queued' | 'running' | 'done' | 'error' | 'cancelled'
  total: number
  done: number
  percent: number
  current_page: number
  pages: { page: number; status: string; line_count?: number }[]
  error: string
}

interface BookImportResultPage {
  page: number
  hakubun: string
  kaeriten_text: string
  kakikudashi: string
}

interface BookImportResult {
  title: string
  pid: string
  pages: BookImportResultPage[]
  summary: { ok: number; skip: number; total: number; ocr_sec: number; kun_sec: number }
}

const BOOK_IMPORT_STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '导入中',
  done: '已完成',
  error: '失败',
  cancelled: '已取消',
}

const BOOK_PAGES_PER_SCREEN = 5

interface HistoryItem {
  id: number
  hakubun: string
  created_at: string
  kaeriten_text?: string
  kakikudashi?: string
}

export default function App() {
  const [inputText, setInputText] = useState('')
  // D6: 桌面壳里后端先让出端口、引擎在后台加载，前端要能看出「还没好」
  const [engine, setEngine] = useState<'unknown' | 'loading' | 'ready' | 'failed'>('unknown')
  const [engineErr, setEngineErr] = useState('')
  const [ocrNote, setOcrNote] = useState('')
  const [ocrBusy, setOcrBusy] = useState(false)
  const [ocrHakubun, setOcrHakubun] = useState('')       // OCR 原始白文（纠错基线）
  const [ocrImgUrl, setOcrImgUrl] = useState('')         // 原图预览
  const [hakubun, setHakubun] = useState('')
  const [result, setResult] = useState<KundokuResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [errMsg, setErrMsg] = useState('')
  // NIGHT7: 历史翻回
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([])
  const [historyOpen, setHistoryOpen] = useState(false)
  const [lastRequestId, setLastRequestId] = useState<number | null>(null)
  // D7: 批量 OCR 进度
  const [batch, setBatch] = useState<BatchProgress | null>(null)
  const [batchFiles, setBatchFiles] = useState<File[]>([])
  const [batchErr, setBatchErr] = useState('')
  // N154: 入口 D 整本導入（NDL PID）
  const [importPid, setImportPid] = useState('')
  const [importLimit, setImportLimit] = useState('')
  const [importStart, setImportStart] = useState('')
  const [importJob, setImportJob] = useState<BookImportProgress | null>(null)
  const [importErr, setImportErr] = useState('')
  const [importResult, setImportResult] = useState<BookImportResult | null>(null)
  const [importScreen, setImportScreen] = useState(0)

  function sendToHakubun() {
    setErrMsg('')
    setHakubun(inputText.trim())
  }

  // D6: 引擎就绪探测。sidecar 模式下后端先响应 /health（engine_loaded=false），
  // 引擎在后台线程加载，10~30 秒后才 ready。轮询期间禁用「重新訓読」并提示，
  // 避免用户对着「訓読中…」干等 30 秒还以为卡死了。
  useEffect(() => {
    let cancelled = false
    let tries = 0
    async function tick() {
      tries += 1
      try {
        const r = await fetch(`${API}/health`)
        const d = await r.json()
        if (cancelled) return
        if (d.engine_loaded) {
          setEngine('ready')
          return
        }
        if (d.engine_error) {
          setEngine('failed')
          setEngineErr(String(d.engine_error))
          return
        }
        setEngine('loading')
      } catch {
        if (!cancelled) setEngine('failed')
      }
      if (!cancelled && tries < 90) setTimeout(tick, 1000)
    }
    void tick()
    return () => { cancelled = true }
  }, [])

  async function handleUpload(file: File) {
    setOcrBusy(true)
    setOcrNote('')
    setErrMsg('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      const res = await fetch(`${API}/api/ocr`, { method: 'POST', body: fd })
      const data: OcrResult = await res.json()
      if (data.status === 'ok' && data.hakubun) {
        setHakubun(data.hakubun)
        setOcrHakubun(data.hakubun)                     // 纠错基线
        setOcrImgUrl(URL.createObjectURL(file))         // 行对照用原图
        setOcrNote(
          `OCR 完成（${data.line_count ?? '?'} 行）。白文已填入下方，可修改后点击「訓読}。${DISCLAIMER}`,
        )
      } else {
        setOcrNote(data.note || data.status)
      }
    } catch {
      setOcrNote('OCR 接口调用失败（后端未启动？）')
    } finally {
      setOcrBusy(false)
    }
  }

  async function runKundoku() {
    const text = hakubun.trim()
    if (!text) {
      setErrMsg('白文为空，请先粘贴漢文、上传图片或手动输入。')
      return
    }
    setBusy(true)
    setErrMsg('')
    try {
      const res = await fetch(`${API}/api/kundoku`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          ocr_hakubun: ocrHakubun,
          prev_request_id: lastRequestId,
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        setResult(null)
        setErrMsg(typeof data.detail === 'string' ? data.detail : JSON.stringify(data))
      } else if (data.text_type === 'kana') {
        setResult(null)
        setErrMsg(data.note || '假名文学文本不适用漢文訓読。')
      } else {
        setResult(data)
        if (data.request_id) setLastRequestId(data.request_id)
        setErrMsg('')
      }
    } catch {
      setResult(null)
      setErrMsg('后端调用失败：请确认 uvicorn 已在 8000 端口启动。')
    } finally {
      setBusy(false)
    }
  }

  // D7: 批量 OCR——提交后台作业后轮询进度，进度条按 done/total 走
  async function runBatchOcr() {
    if (batchFiles.length === 0) {
      setBatchErr('请先选择至少一张图片。')
      return
    }
    setBatchErr('')
    setBatch(null)
    setOcrNote('')
    try {
      const fd = new FormData()
      for (const f of batchFiles) fd.append('files', f)
      const res = await fetch(`${API}/api/ocr/batch/async`, { method: 'POST', body: fd })
      const data = await res.json()
      if (!res.ok) {
        setBatchErr(typeof data.detail === 'string' ? data.detail : '提交失败')
        return
      }
      await pollBatch(data.job_id)
    } catch {
      setBatchErr('批量 OCR 提交失败（后端未启动？）')
    }
  }

  async function pollBatch(jobId: string) {
    const started = Date.now()
    // 首次加载模型要几十秒，轮询上限放到 15 分钟（20 张图实测约 8 分钟）
    while (Date.now() - started < 15 * 60 * 1000) {
      try {
        const r = await fetch(`${API}/api/ocr/batch/${jobId}`)
        if (!r.ok) {
          const e = await r.json().catch(() => ({}))
          setBatchErr(typeof e.detail === 'string' ? e.detail : `进度查询失败 ${r.status}`)
          return
        }
        const s: BatchProgress = await r.json()
        setBatch(s)
        if (s.status === 'done' || s.status === 'error' || s.status === 'cancelled') {
          if (s.status === 'done') {
            const ok = s.results.filter((x) => x.status === 'ok').length
            const text = s.results
              .filter((x) => x.status === 'ok' && x.hakubun)
              .map((x) => x.hakubun)
              .join('\n')
            if (text) {
              setHakubun(text)
              setOcrHakubun(text)
              setOcrImgUrl('')
            }
            setOcrNote(`批量 OCR 完成：${ok}/${s.total} 张成功，用时 ${s.elapsed_sec}s。白文已填入下方，可修改后点击「訓読}。${DISCLAIMER}`)
          } else if (s.status === 'error') {
            setBatchErr(s.error || '批量 OCR 失败')
          }
          return
        }
      } catch {
        setBatchErr('进度查询中断（后端断开？）')
        return
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    setBatchErr('轮询超时（15 分钟），作业可能仍在后台跑。')
  }

  // N154: 入口 D——整本導入。提交 NDL PID，后台 OCR+訓読，轮询进度（形態照入口 C）。
  async function runBookImport() {
    const pid = importPid.trim()
    if (!pid || !/^\d+$/.test(pid)) {
      setImportErr('PID 必须为纯数字。')
      return
    }
    setImportErr('')
    setImportJob(null)
    setImportResult(null)
    setImportScreen(0)
    const limit = importLimit.trim() === '' ? 0 : Number(importLimit)
    const start = importStart.trim() === '' ? 0 : Number(importStart)
    if (!Number.isInteger(limit) || limit < 0 || !Number.isInteger(start) || start < 0) {
      setImportErr('limit / start 必须是非负整数（留空 = 全本 / 从头）。')
      return
    }
    try {
      const res = await fetch(`${API}/api/books/import`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pid, limit, start }),
      })
      const data = await res.json().catch(() => ({}))
      if (res.status !== 202 && !res.ok) {
        setImportErr(typeof data.detail === 'string' ? data.detail : `提交失败（HTTP ${res.status}）`)
        return
      }
      if (!data.job_id) {
        setImportErr('提交失败：未返回 job_id。')
        return
      }
      await pollBookImport(data.job_id)
    } catch {
      setImportErr('整本導入提交失败（后端未启动？）')
    }
  }

  async function pollBookImport(jobId: string) {
    const started = Date.now()
    // 整本页数多（OCR+訓読逐页），轮询上限放到 30 分钟
    while (Date.now() - started < 30 * 60 * 1000) {
      try {
        const r = await fetch(`${API}/api/books/import/${jobId}`)
        if (!r.ok) {
          const e = await r.json().catch(() => ({}))
          setImportErr(typeof e.detail === 'string' ? e.detail : `进度查询失败 ${r.status}`)
          return
        }
        const s: BookImportProgress = await r.json()
        setImportJob(s)
        if (s.status === 'done') {
          await loadBookImportResult(jobId)
          return
        }
        if (s.status === 'error') {
          setImportErr(s.error || '整本導入失败')
          return
        }
        if (s.status === 'cancelled') {
          return
        }
      } catch {
        setImportErr('进度查询中断（后端断开？）')
        return
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    setImportErr('轮询超时（30 分钟），作业可能仍在后台跑。')
  }

  async function loadBookImportResult(jobId: string) {
    try {
      const r = await fetch(`${API}/api/books/import/${jobId}/result`)
      if (!r.ok) {
        const e = await r.json().catch(() => ({}))
        setImportErr(typeof e.detail === 'string' ? e.detail : `结果获取失败 ${r.status}`)
        return
      }
      const data: BookImportResult = await r.json()
      setImportResult(data)
      setImportScreen(0)
    } catch {
      setImportErr('结果获取中断（后端断开？）')
    }
  }

  async function cancelBookImport() {
    const jobId = importJob?.job_id
    if (!jobId) return
    try {
      await fetch(`${API}/api/books/import/${jobId}/cancel`, { method: 'POST' })
    } catch {
      setImportErr('取消失败（后端断开？）')
    }
  }

  // N154: 整本 EPUB——全本書き下し文を POST 直渡（形態照「白文 EPUB」按钮）。
  async function downloadBookEpub() {
    if (!importResult || importResult.pages.length === 0) return
    const chapters = importResult.pages.map((p) => ({
      hakubun: p.hakubun,
      kakikudashi: p.kakikudashi,
      kaeriten_text: p.kaeriten_text,
    }))
    try {
      const res = await fetch(`${API}/api/export/epub`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: importResult.title || '漢文 書き下し', chapters }),
      })
      if (!res.ok) {
        const e = await res.json().catch(() => ({}))
        setImportErr(typeof e.detail === 'string' ? e.detail : '整本 EPUB 出力に失敗しました (HTTP ' + res.status + ')。')
        return
      }
      saveBlob(await res.blob(), 'kundoku_book_' + (importResult.pid || 'book') + '_' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.epub')
    } catch {
      setImportErr('整本 EPUB 出力に失敗しました（ネットワーク？）。')
    }
  }

  // NIGHT7: 行別対照——OCR 行与当前白文行并排，改过的行高亮
  const ocrLines = ocrHakubun ? ocrHakubun.replace(/\r/g, '').split('\n').filter((l) => l.trim() !== '') : []
  const curLines = hakubun ? hakubun.replace(/\r/g, '').split('\n').filter((l) => l.trim() !== '') : []

  // NIGHT151: 白文/OCR文本变化后，对全部 .lineinput 重跑自增高
  useEffect(() => {
    const lineInputs = document.querySelectorAll<HTMLTextAreaElement>('.lineinput')
    lineInputs.forEach((el) => {
      el.style.height = 'auto'
      el.style.height = `${el.scrollHeight}px`
    })
  }, [hakubun, ocrHakubun])

  // NIGHT10: 导出三件套（复制 / txt 下载 / 打印）
  function resultAsText(): string {
    if (!result) return ''
    const parts: string[] = []
    parts.push('【返り点付き原文】\n' + (result.kaeriten_text_raw || result.kaeriten_text || '—').trim())
    parts.push('【書き下し文】\n' + (result.kakikudashi || '—').trim())
    parts.push('【現代語訳】\n' + ((result.modern || '待接入 LLM（占位）') as string).trim())
    if (result.glossary.length > 0) {
      parts.push('【語釈】\n' + result.glossary.map((g) => `${g.word}（${g.reading || ''}）：${g.meaning}`).join('\n'))
    }
    parts.push('— ' + DISCLAIMER)
    return parts.join('\n\n')
  }

  async function copyResult() {
    try {
      await navigator.clipboard.writeText(resultAsText())
      setErrMsg('已复制到剪贴板。')
    } catch {
      setErrMsg('复制失败（浏览器权限？）。')
    }
  }

  function downloadTxt() {
    const blob = new Blob([resultAsText()], { type: 'text/plain;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'kundoku_' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.txt'
    a.click()
    URL.revokeObjectURL(a.href)
  }

  function printResult() {
    window.print()
  }

  // NIGHT52: EPUB 書き出し（縦書き）。結果が落庫済み（request_id あり）のときだけ有効。
  function saveBlob(blob: Blob, name: string) {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = name
    a.click()
    URL.revokeObjectURL(a.href)
  }

  async function downloadEpub() {
    const rid = result?.request_id
    if (!rid) return
    try {
      const res = await fetch(`${API}/api/export/epub?ids=${rid}`)
      if (!res.ok) {
        setErrMsg('EPUB 出力に失敗しました (HTTP ' + res.status + ')。')
        return
      }
      saveBlob(await res.blob(), 'kundoku_' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.epub')
    } catch {
      setErrMsg('EPUB 出力に失敗しました（ネットワーク？）。')
    }
  }

  // NIGHT53: 白文 EPUB——未训读の白文（批量 OCR / 纠错后文本）を POST で直接書き出す。
  async function downloadEpubRaw() {
    const text = hakubun.trim()
    if (!text) return
    try {
      const res = await fetch(`${API}/api/export/epub`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: '漢文 白文', chapters: [{ hakubun: text }] }),
      })
      if (!res.ok) {
        setErrMsg('EPUB 出力に失敗しました (HTTP ' + res.status + ')。')
        return
      }
      saveBlob(await res.blob(), 'hakubun_' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.epub')
    } catch {
      setErrMsg('EPUB 出力に失敗しました（ネットワーク？）。')
    }
  }

  function editLine(idx: number, newText: string) {
    const lines = [...curLines]
    while (lines.length <= idx) lines.push('')
    lines[idx] = newText
    setHakubun(lines.join('\n'))
  }

  async function loadHistory() {
    try {
      const res = await fetch(`${API}/api/history?limit=20`)
      const data = await res.json()
      setHistoryItems(data.items || [])
      setHistoryOpen(true)
    } catch {
      setErrMsg('履歴の取得に失敗（后端未启动？）')
    }
  }

  function restoreHistory(item: HistoryItem) {
    setHakubun(item.hakubun)
    if (item.kaeriten_text && item.kakikudashi) {
      setResult({
        hakubun: item.hakubun,
        kaeriten_text: item.kaeriten_text,
        kakikudashi: item.kakikudashi,
        modern: '',
        glossary: [],
        request_id: item.id,
      })
      setLastRequestId(item.id)
    }
    setErrMsg('')
  }

  return (
    <div className="layout">
      <header className="header">
        <h1>漢文 → 書き下し文</h1>
        <p className="sub">Night 7：OCR 行別対照 + 纠错 + 历史翻回 / 訓読 UD-Kundoku / LLM 占位</p>
        {engine === 'loading' && <p className="warn">引擎加载中…（首次启动约 10–30 秒，加载完即可訓読）</p>}
        {engine === 'failed' && <p className="error">引擎未就绪：{engineErr || '后端无响应'}</p>}
      </header>

      <div className="left-pane">
        <section className="card">
          <h2>输入</h2>
          <div className="entries">
            <div className="entry">
              <h3>入口 A：粘贴漢文文本</h3>
              <textarea
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={'例：王顧左右而言他'}
                rows={5}
              />
              <button onClick={sendToHakubun} disabled={!inputText.trim()}>
                → 送入白文
              </button>
            </div>
            <div className="entry">
              <h3>入口 B：上传图片（くずし字）</h3>
              <input
                type="file"
                accept="image/*"
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (f) void handleUpload(f)
                }}
                disabled={ocrBusy}
              />
              {ocrBusy && <p className="muted">OCR 处理中…（首次调用要加载模型，请稍候）</p>}
              {ocrNote && <p className={ocrNote.startsWith('OCR 完成') || ocrNote.startsWith('批量 OCR 完成') ? 'muted' : 'warn'}>{ocrNote}</p>}
            </div>
            <div className="entry">
              <h3>入口 C：批量上传（多张，带进度）</h3>
              <input
                type="file"
                accept="image/*"
                multiple
                onChange={(e) => {
                  setBatchFiles(Array.from(e.target.files ?? []))
                  setBatch(null)
                  setBatchErr('')
                }}
                disabled={batch !== null && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued')}
              />
              <div className="row">
                <button
                  onClick={runBatchOcr}
                  disabled={batchFiles.length === 0 || (batch !== null && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued'))}
                >
                  {batch && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued')
                    ? '批量識別中…'
                    : `批量識別（${batchFiles.length} 张）`}
                </button>
                {batch && batch.status === 'running' && (
                  <button className="ghost" onClick={() => void fetch(`${API}/api/ocr/batch/${batch.job_id}/cancel`, { method: 'POST' })}>
                    取消
                  </button>
                )}
              </div>

              {batch && (
                <div className="progressbox">
                  <div className="progressbar" role="progressbar"
                       aria-valuenow={batch.percent} aria-valuemin={0} aria-valuemax={100}>
                    <div className="progressfill" style={{ width: `${batch.percent}%` }} />
                  </div>
                  <p className="muted small progressline">
                    {STATUS_LABEL[batch.status] ?? batch.status}　
                    {batch.done}/{batch.total} 张（{batch.percent}%）
                    {batch.phase ? `　·　${PHASE_LABEL[batch.phase] ?? batch.phase} ${batch.phase_done}/${batch.phase_total}` : ''}
                    {`　·　${batch.elapsed_sec}s`}
                  </p>
                  {batch.current_file && <p className="muted small">当前：{batch.current_file}</p>}
                  {batch.error && <p className="error">{batch.error}</p>}
                  {batch.results.length > 0 && (
                    <ul className="batchresults">
                      {batch.results.map((x, i) => (
                        <li key={i} className={x.status === 'ok' ? '' : 'warn'}>
                          {x.file} — {x.status === 'ok' ? `${x.line_count ?? '?'} 行 / ${x.elapsed_sec ?? '?'}s` : `${x.status}`}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {batchErr && <p className="error">{batchErr}</p>}
            </div>
            {/* 入口 D：整本导入（NDL PID） */}
            <div className="entry">
              <h3>入口 D：整本導入（NDL PID）</h3>
              <div className="row" style={{ gap: '8px', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                <div style={{ flex: '1 1 200px', minWidth: '180px' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>NDL 图书 PID（纯数字）</label>
                  <input
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    value={importPid}
                    onChange={(e) => setImportPid(e.target.value)}
                    placeholder="例：9973821"
                    style={{ width: '100%', padding: '8px', fontSize: '1rem', border: '1px solid #bbb', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                </div>
                <div style={{ flex: '0 0 100px', minWidth: '90px' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>limit（可选）</label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={importLimit}
                    onChange={(e) => setImportLimit(e.target.value)}
                    placeholder="留空=全本"
                    style={{ width: '100%', padding: '8px', fontSize: '1rem', border: '1px solid #bbb', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                </div>
                <div style={{ flex: '0 0 100px', minWidth: '90px' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>start（可选）</label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={importStart}
                    onChange={(e) => setImportStart(e.target.value)}
                    placeholder="留空=从头"
                    style={{ width: '100%', padding: '8px', fontSize: '1rem', border: '1px solid #bbb', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                </div>
              </div>
              <div className="row">
                <button
                  onClick={runBookImport}
                  disabled={!importPid.trim() || !/^\d+$/.test(importPid.trim()) || importJob !== null && (importJob.status === 'running' || importJob.status === 'queued')}
                >
                  {importJob && (importJob.status === 'running' || importJob.status === 'queued')
                    ? '整本導入中…'
                    : '整本導入'}
                </button>
                {importJob && importJob.status === 'running' && (
                  <button className="ghost" onClick={cancelBookImport}>
                    取消
                  </button>
                )}
              </div>

              {importJob && (
                <div className="progressbox">
                  <div className="progressbar" role="progressbar"
                       aria-valuenow={importJob.percent} aria-valuemin={0} aria-valuemax={100}>
                    <div className="progressfill" style={{ width: `${importJob.percent}%` }} />
                  </div>
                  <p className="muted small progressline">
                    {BOOK_IMPORT_STATUS_LABEL[importJob.status] ?? importJob.status}　
                    {importJob.done}/{importJob.total} 页（{importJob.percent}%）
                    {importJob.current_page > 0 ? `　·　当前页：${importJob.current_page}` : ''}
                  </p>
                  {importJob.pages.length > 0 && (
                    <ul className="batchresults">
                      {importJob.pages.map((x, i) => (
                        <li key={i} className={x.status === 'ok' ? '' : 'warn'}>
                          第 {x.page} 页 — {x.status === 'ok' ? `${x.line_count ?? '?'} 行` : x.status}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {importErr && <p className="error">{importErr}</p>}
            </div>
          </div>
        </section>

        <section className="card">
          <h2>白文（可编辑）</h2>
          <textarea
            value={hakubun}
            onChange={(e) => setHakubun(e.target.value)}
            placeholder={'OCR / 粘贴得到的白文会显示在这里，可直接修改后点击「訓読}。'}
            rows={6}
          />
          <div className="row">
            <button onClick={runKundoku} disabled={busy || !hakubun.trim()}>
              {busy ? '訓読中…' : '訓読'}
            </button>
            <button className="ghost" onClick={loadHistory}>履歴（翻回上一条）</button>
          </div>
          {errMsg && <p className="error">{errMsg}</p>}
        </section>

        {/* NIGHT7: 行別対照（OCR ↔ 手改） */}
        {ocrLines.length > 0 && (
          <section className="card">
            <h2>行別対照（改过的行会高亮，訓読只重算提交的文本）</h2>
            <div className="linecompare">
              <div className="imgcol">
                {ocrImgUrl && <img src={ocrImgUrl} alt="原图" />}
              </div>
              <div className="linescol">
                {curLines.map((line, idx) => {
                  const orig = ocrLines[idx] ?? ''
                  const changed = line !== orig
                  return (
                    <div key={idx} className={'linerow' + (changed ? ' changed' : '')}>
                      <span className="lineno">{idx + 1}</span>
                      <span className="origline">{orig || '（新行）'}</span>
                      <textarea
                        className="lineinput"
                        rows={1}
                        value={line}
                        onChange={(e) => editLine(idx, e.target.value)}
                        onInput={(e) => {
                          const target = e.currentTarget
                          target.style.height = 'auto'
                          target.style.height = target.scrollHeight + 'px'
                        }}
                        ref={(el) => {
                          if (el) {
                            el.style.height = 'auto'
                            el.style.height = el.scrollHeight + 'px'
                          }
                        }}
                      />
                    </div>
                  )
                })}
                {curLines.length === 0 && <p className="muted">白文为空。</p>}
              </div>
            </div>
          </section>
        )}

        {/* NIGHT7: 历史翻回 */}
        {historyOpen && (
          <section className="card">
            <h2>履歴（最近 20 条，点一条翻回）</h2>
            <ul className="historylist">
              {historyItems.map((h) => (
                <li key={h.id}>
                  <button className="ghost small" onClick={() => restoreHistory(h)}>
                    #{h.id} {h.created_at} — {h.hakubun.slice(0, 24)}…
                  </button>
                </li>
              ))}
              {historyItems.length === 0 && <li className="muted">还没有记录。</li>}
            </ul>
          </section>
        )}
      </div>

      <section className="card output-pane">
        <h2>输出</h2>
        <div className="row export-row">
          <button className="ghost" onClick={copyResult} disabled={!result}>一键复制</button>
          <button className="ghost" onClick={downloadTxt} disabled={!result}>下载 txt</button>
          <button className="ghost" onClick={() => void downloadEpub()} disabled={!result?.request_id}>EPUB 出力</button>
          <button className="ghost" onClick={() => void downloadEpubRaw()} disabled={!hakubun.trim()}>白文 EPUB</button>
          <button className="ghost" onClick={printResult} disabled={!result}>打印</button>
        </div>
        <div className="outputs">
          <div className="out">
            <h3>① 返り点付き原文</h3>
            {result ? (
              <VerticalKaeriten raw={result.kaeriten_text_raw || result.kaeriten_text} />
            ) : (
              <pre>—</pre>
            )}
            <p className="muted small">{DISCLAIMER}</p>
          </div>
          <div className="out">
            <h3>② 書き下し文</h3>
            {result?.kakikudashi ? <VerticalPlain text={result.kakikudashi} /> : <pre>—</pre>}
            <p className="muted small">{DISCLAIMER}</p>
          </div>
          <div className="out">
            <h3>③ 現代語訳</h3>
            <pre className="placeholder">{result?.modern || '待接入 LLM（占位）'}</pre>
            <p className="muted small">{DISCLAIMER}</p>
          </div>
          <div className="out">
            <h3>④ 語釈</h3>
            {result && result.glossary.length > 0 ? (
              <ul className="glossary">
                {result.glossary.map((g, i) => (
                  <li key={i}>
                    {g.word}
                    {g.reading ? `（${g.reading}）` : ''}： {g.meaning}
                  </li>
                ))}
              </ul>
            ) : (
              <pre className="placeholder">待接入 LLM（占位）</pre>
            )}
            <p className="muted small">{DISCLAIMER}</p>
          </div>
        </div>
      </section>

      {/* N154: 整本導入结果——分页显示（每屏 5 页） */}
      {importResult && importResult.pages.length > 0 && (
        <section className="card import-result-section">
          <h2>整本結果：{importResult.title || '未知书名'} (PID: {importResult.pid})</h2>
          <div className="row export-row" style={{ marginBottom: '10px' }}>
            <button className="ghost" onClick={downloadBookEpub} disabled={!importResult.pages.length}>
              整本 EPUB
            </button>
            <span className="muted small" style={{ alignSelf: 'center', marginLeft: '12px' }}>
              共 {importResult.pages.length} 页 / {importResult.summary.ok} 成功 / {importResult.summary.skip} 跳过
            </span>
          </div>
          <div className="importpages" style={{ minWidth: 0 }}>
            {importResult.pages.slice(importScreen * BOOK_PAGES_PER_SCREEN, (importScreen + 1) * BOOK_PAGES_PER_SCREEN).map((page) => (
              <div key={page.page} className="importpage-card" style={{ minWidth: 0, overflowX: 'hidden' }}>
                <div className="out">
                  <h3>第 {page.page} 页</h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', minWidth: 0 }}>
                    <div>
                      <h4 style={{ margin: '0 0 6px', fontSize: '0.9rem', color: '#5c4a2a' }}>返り点付き原文</h4>
                      <VerticalKaeriten raw={page.kaeriten_text} />
                    </div>
                    <div>
                      <h4 style={{ margin: '0 0 6px', fontSize: '0.9rem', color: '#5c4a2a' }}>書き下し文</h4>
                      <VerticalPlain text={page.kakikudashi} />
                    </div>
                  </div>
                  <p className="muted small">{DISCLAIMER}</p>
                </div>
              </div>
            ))}
          </div>
          {Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN) > 1 && (
            <div className="pagenav" style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '12px', marginTop: '12px', flexWrap: 'wrap' }}>
              <button className="ghost" onClick={() => setImportScreen(s => Math.max(0, s - 1))} disabled={importScreen === 0}>
                上一頁
              </button>
              <span className="muted" style={{ fontSize: '0.9rem' }}>
                第 {importScreen + 1} / {Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN)} 屏
              </span>
              <button className="ghost" onClick={() => setImportScreen(s => Math.min(Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN) - 1, s + 1))} disabled={importScreen >= Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN) - 1}>
                下一頁
              </button>
            </div>
          )}
          {importErr && <p className="error">{importErr}</p>}
        </section>
      )}
    </div>
  )
}
