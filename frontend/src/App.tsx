import { useEffect, useRef, useState } from 'react'
import './App.css'
import { PrivacyPolicy, TermsOfUse } from './legal'
import { TourGuide, TOUR_DONE_KEY } from './tour'

// N167: 上屏文案一律日语（代码注释保留中文）。后端返回的 detail / message / note / job error
// 多为中文，一律不原文上屏：错误按「场景 × HTTP 状态」取日语（HTTP_ERROR_JA），成功提示用
// 前端日语（MSG_*），未知状态走 GENERIC_ERROR。
const DISCLAIMER = 'AI による下書きです。参考程度にとどめ、原文と専門的な判断を優先してください。'
const GENERIC_ERROR = 'エラーが発生しました。しばらくしてから再度お試しください。'
const NETWORK_ERROR = 'サーバーに接続できませんでした。しばらくしてから再度お試しください。'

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

// udkanbun の返り点合字（U+3191–U+319F）→ 通用写法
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
  '': '準備中',
  detect: '行の検出',
  recognize: '文字の認識',
}

const STATUS_LABEL: Record<string, string> = {
  queued: '待機中',
  loading: 'モデルを読み込み中（初回は約 10〜50 秒）',
  running: '認識中',
  done: '完了',
  error: '失敗',
  cancelled: 'キャンセル済み',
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
  queued: '待機中',
  running: '取り込み中',
  done: '完了',
  error: '失敗',
  cancelled: 'キャンセル済み',
}

const BOOK_PAGES_PER_SCREEN = 5

interface HistoryItem {
  id: number
  hakubun: string
  created_at: string
  kaeriten_text?: string
  kakikudashi?: string
  modern?: string
  glossary?: { word: string; reading?: string; meaning?: string }[]
}

// N163: 认证/配额 UI（§6 前后端边界）
interface AuthUser {
  id: number
  email: string
  status: string
  email_verified_at?: string | null
  created_at_utc?: string
}

// GET /api/quota 的响应形状（db.get_quota_status）
interface QuotaStatus {
  subject_type: 'user' | 'guest_ip'
  limit: number
  committed: number
  reserved: number
  remaining: number
  period_start: string
  reset_at: string
}

// N163: 401/429 详情（后端 429 detail 为对象，含 reset_at/requested/limit/used）
interface QuotaExceededDetail {
  message?: string
  limit?: number
  used?: number
  requested?: number
  reset_at?: string
}

function fmtLocalTime(iso: string): string {
  // reset_at 为 UTC ISO-8601 Z 时间戳，仅展示转换（设计稿 §1/§4）
  try {
    return new Date(iso).toLocaleString('sv-SE', { hour12: false })
  } catch {
    return iso
  }
}

// N163: 统一请求助手——一律 credentials: 'include'（§6：历史/任务/EPUB 都带 cookie）。
// 状态变更 POST 附带 X-CSRF-Token（双重 cookie CSRF，auth.verify_csrf_and_origin）。
function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.method && init.method !== 'GET' && init.method !== 'HEAD') {
    const csrf = readCookie('csrf_token')
    if (csrf) headers.set('X-CSRF-Token', csrf)
  }
  return fetch(`${API}${input}`, {
    ...init,
    headers,
    credentials: 'include',
  })
}

function readCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
  return m ? decodeURIComponent(m[1]) : null
}

// N163: 401 后刷新登录状态（§6：401 提供登录/注册入口）
// N168 N1: 同时带回 registration_open（/api/auth/me 新增字段），用于隐藏注册 tab
async function fetchAuthState(): Promise<{ user: AuthUser | null; registrationOpen: boolean }> {
  try {
    const res = await apiFetch('/api/auth/me')
    if (!res.ok) return { user: null, registrationOpen: true }
    const data = await res.json()
    return {
      user: data.authenticated ? data.user : null,
      registrationOpen: data.registration_open !== false,
    }
  } catch {
    return { user: null, registrationOpen: true }
  }
}

// N163: 配额查询（访客/会员主体由服务端判定）
async function fetchQuota(): Promise<QuotaStatus | null> {
  try {
    const res = await apiFetch('/api/quota')
    if (!res.ok) return null
    return await res.json() as QuotaStatus
  } catch {
    return null
  }
}

// ---------------------------------------------------------------------------
// N167: 上屏日语文案（后端中文不上屏）
// ---------------------------------------------------------------------------

// 认证各动作的成功/提示文案。后端 message 为中文，不显示；一律取这里的日语。
const MSG_REGISTERED =
  'ご入力のメールアドレスが未登録の場合は、確認メールをお送りしました。メールボックスをご確認ください。'
const MSG_VERIFIED = 'メール確認が完了しました。'
const MSG_RESENT = 'アカウントが未確認の場合は、確認メールを再送しました。メールボックスをご確認ください。'
const MSG_LOGGED_IN = 'ログインしました。'
const MSG_LOGGED_OUT = 'ログアウトしました。'
const MSG_FORGOT =
  '確認済みのメールアドレスであれば、再設定用リンクをお送りしました。メールボックスをご確認ください。'
const MSG_RESET = 'パスワードを再設定しました。新しいパスワードで再度ログインしてください。'
const ERR_RESEND_NO_EMAIL = '確認メールの宛先となるメールアドレスを先に入力してください。'

// 错误文案——「场景 × HTTP 状态」。场景键与调用点一一对应；表里没有的状态走
// httpErrorMessage 的通用分支，再不明则 GENERIC_ERROR。后端 detail 一律不读。
const ERR_REJECTED = 'リクエストを完了できませんでした。ページを再読み込みして再度お試しください。'
const ERR_TOO_MANY = 'リクエストが集中しています。しばらくしてから再度お試しください。'

const HTTP_ERROR_JA: Record<string, Record<number, string>> = {
  register: {
    400: 'メールアドレスまたはパスワードに誤りがあります。メールアドレスの形式と、パスワードが 12〜128 文字の推測されにくいものであるかをご確認ください。',
    403: ERR_REJECTED,
    429: ERR_TOO_MANY,
    503: '現在、会員登録をご利用いただけません。しばらくしてから再度お試しください。',
  },
  login: {
    400: 'メールアドレスとパスワードをご確認ください。',
    401: 'メールアドレスまたはパスワードが正しくありません。',
    403: 'アカウントのメール確認が済んでいません。確認メールをご確認いただくか、「メール確認」から確認メールを再送してください。',
    429: 'ログインの試行回数が多すぎます。15 分ほど待ってから再度お試しください。',
  },
  verify: {
    400: '確認リンクが無効か、有効期限が切れています。',
  },
  resend: {
    400: 'メールアドレスの形式をご確認ください。',
    403: ERR_REJECTED,
    429: ERR_TOO_MANY,
    503: '現在、確認メールを送信できません。しばらくしてから再度お試しください。',
  },
  forgot: {
    400: 'メールアドレスの形式をご確認ください。',
    403: ERR_REJECTED,
    429: ERR_TOO_MANY,
    503: '現在、再設定用メールを送信できません。しばらくしてから再度お試しください。',
  },
  reset: {
    400: 'パスワードを再設定できませんでした。再設定用リンクが無効か期限切れの可能性があります。リンクをご確認いただくか、パスワードが 12〜128 文字の推測されにくいものであるかをご確認ください。',
    403: ERR_REJECTED,
  },
  kundoku: {
    400: '白文が空か、訓読できる文字が含まれていません。白文をご確認ください。',
    503: '訓読エンジンの準備ができていません。しばらくしてから再度お試しください。',
  },
  ocr: {
    400: '画像を選択してください。',
    429: 'OCR のリクエストが集中しています。しばらくしてから再度お試しください。',
  },
  batch: {
    400: '画像を選択してください（一度に 20 枚まで）。',
  },
  import: {
    400: 'PID・limit・start の値をご確認ください（PID は数字のみ、limit／start は 0 以上の整数）。',
  },
  epub: {
    400: 'EPUB を出力できませんでした。内容をご確認ください。',
    404: '出力できる訓読結果がありません。',
  },
}

function httpErrorMessage(scene: string, status: number): string {
  const sceneTable = HTTP_ERROR_JA[scene]
  if (sceneTable && sceneTable[status]) return sceneTable[status]
  if (status === 400 || status === 422) return '入力内容に誤りがあります。ご確認のうえ再度お試しください。'
  if (status === 401) return '利用者を確認できませんでした。ページを再読み込みするか、ログインして再度お試しください。'
  if (status === 403) return ERR_REJECTED
  if (status === 404) return '対象が見つかりませんでした。サーバーの再起動により取り消された可能性があります。もう一度最初からお試しください。'
  if (status === 413) return 'ファイルサイズが大きすぎます（1 ファイル 20MB まで）。'
  if (status === 429) return ERR_TOO_MANY
  return GENERIC_ERROR
}

// OCR 失败：HTTP 200 + status≠ok 时后端在 note 里给中文理由，不上屏，按状态码取日语。
// OCR_STATUS_LABEL 用于单张（整句），OCR_ITEM_LABEL 用于批量／整本的逐项列表（短语）。
const OCR_FAILED = 'OCR 処理に失敗しました。'
const OCR_STATUS_LABEL: Record<string, string> = {
  empty: '画像から文字を検出できませんでした。',
  too_large: 'ファイルサイズが大きすぎます（1 ファイル 20MB まで）。',
  not_implemented_yet: 'OCR エンジンが設置されていないため、利用できません。',
  ocr_error: OCR_FAILED,
}
const OCR_ITEM_LABEL: Record<string, string> = {
  empty: '文字未検出',
  too_large: 'サイズ超過（20MB まで）',
  not_implemented_yet: 'OCR エンジン未設置',
  ocr_error: 'OCR 失敗',
}
const OCR_DONE_PREFIX = 'OCR 完了'
const BATCH_OCR_DONE_PREFIX = '一括 OCR 完了'
const BATCH_OCR_FAILED = '一括 OCR に失敗しました。'
const BOOK_IMPORT_FAILED = '一冊の取り込みに失敗しました。'

// 假名分流：后端 note 为中文，按返回形状区分三种情形（不读 note 原文）。
// N169: 训读体/假名文不再空 modern/glossary，而是提供現代語訳＋語釈，
// kakikudashi 为原文直出。红字文案改为与新行为一致的口径。
const KANA_NOTE =
  'かなを主とするテキスト（仮名文学・訓読体・侯文など）は漢文訓読の対象外のため、'
  + '訓読変換は行いません（書き下し文は原文のまま表示）。代わりに現代語訳と語釈のみ表示しています。'
const KANA_RUBY_KUNDOKU_NOTE =
  '白文に全角括弧のルビ注記が含まれているため、注記を除いた末尾部分のみを訓読しました。'
const KANA_RUBY_PASSTHROUGH_NOTE =
  '白文に全角括弧のルビ注記が含まれているため、注記を除いた末尾部分はそのまま出力しました（一文以内のため訓読はしていません）。'
// N170: 変体漢文・万葉仮名（text_type='hentai'）は訓読変換を行わず原文直出＋
// 現代語訳・語釈のみ。后端 note 不上屏，前端按 text_type 出红字说明。
const HENTAI_NOTE =
  '変体漢文・万葉仮名のため訓読変換は行わず、現代語訳と語釈のみ表示しています。'

// 配额上限的展示默认值（与后端 db.get_quota_status 一致：访客 5000／会员 70000）。
// 仅在 /api/quota 取不到时用于 title 说明；竖排条此时显示「不明」，不虚报剩余数。
const GUEST_LIMIT_DEFAULT = 5000
const USER_LIMIT_DEFAULT = 70000
const QUOTA_UNKNOWN = '本日残り不明'

// N167: 阿拉伯数字 → 汉字数字（日文万进法：一〜九・十・百・千・万・零）。
//   0→零、10→十、100→百、1000→千、1001→千一、10000→一万、12345→一万二千三百四十五
// 范围外（负数／非整数／1 亿以上／NaN）原样返回带分隔的阿拉伯数字，不抛错、不显示错字。
const KANJI_DIGITS = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九']

function fourDigitKanji(n: number): string {
  // 0〜9999 → 十百千；千／百／十前的一省略（十、百、千），与中文习惯不同
  let out = ''
  const thousands = Math.floor(n / 1000)
  const hundreds = Math.floor((n % 1000) / 100)
  const tens = Math.floor((n % 100) / 10)
  const ones = n % 10
  if (thousands > 0) out += (thousands === 1 ? '' : KANJI_DIGITS[thousands]) + '千'
  if (hundreds > 0) out += (hundreds === 1 ? '' : KANJI_DIGITS[hundreds]) + '百'
  if (tens > 0) out += (tens === 1 ? '' : KANJI_DIGITS[tens]) + '十'
  if (ones > 0) out += KANJI_DIGITS[ones]
  return out
}

function toKanjiNumber(n: number): string {
  if (!Number.isSafeInteger(n) || n < 0 || n >= 100000000) return Number.isFinite(n) ? n.toLocaleString('ja-JP') : '?'
  if (n === 0) return KANJI_DIGITS[0]
  const man = Math.floor(n / 10000)
  const rest = n % 10000
  let out = ''
  if (man > 0) out += fourDigitKanji(man) + '万'   // 万位的一不省略：一万（区别于 千／百／十）
  if (rest > 0) out += fourDigitKanji(rest)
  return out
}

// 竖排条／页脚的文案与 title（悬停给阿拉伯数字详情：残り／上限／重置时刻）
function quotaStripText(q: QuotaStatus | null): string {
  return q ? `本日残り${toKanjiNumber(q.remaining)}字` : QUOTA_UNKNOWN
}

function quotaDetailText(q: QuotaStatus | null, isMember: boolean): string {
  const num = (n: number) => n.toLocaleString('ja-JP')
  if (!q) {
    return `残り 取得できませんでした ／ 上限 ${num(isMember ? USER_LIMIT_DEFAULT : GUEST_LIMIT_DEFAULT)} 字／日`
  }
  const who = q.subject_type === 'user' ? '会員' : '訪問者は IP 単位で共有'
  return `残り ${num(q.remaining)} ／ 上限 ${num(q.limit)} 字／日（${who}）／ リセット ${fmtLocalTime(q.reset_at)}（現地時間）`
}

export default function App() {
  const [inputText, setInputText] = useState('')
  const [legalView, setLegalView] = useState<'none' | 'privacy' | 'terms'>('none')
  // N200: 初回訪問のみ使い方ガイドを自動表示（localStorage で既読管理、フッターから再表示可）
  const [tourOpen, setTourOpen] = useState(false)
  useEffect(() => {
    try {
      if (!localStorage.getItem(TOUR_DONE_KEY)) setTourOpen(true)
    } catch { /* private mode 等は表示しない */ }
  }, [])
  // D6: 桌面壳里后端先让出端口、引擎在后台加载，前端要能看出「还没好」
  const [engine, setEngine] = useState<'unknown' | 'loading' | 'ready' | 'failed'>('unknown')
  // N167: engine_error 原文（后端中文／异常文本）不再上屏，只保留 setter 供探测循环使用
  const [, setEngineErr] = useState('')
  const [ocrNote, setOcrNote] = useState('')
  const [ocrBusy, setOcrBusy] = useState(false)
  const [ocrHakubun, setOcrHakubun] = useState('')       // OCR 原始白文（纠错基线）
  const [ocrImgUrl, setOcrImgUrl] = useState('')         // 原图预览
  const [hakubun, setHakubun] = useState('')
  const [result, setResult] = useState<KundokuResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [busySec, setBusySec] = useState(0)  // N198: 訓読待ち経過秒（卡死と区別）
  const [errMsg, setErrMsg] = useState('')
  // NIGHT7: 历史翻回
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([])
  const [historyOpen, setHistoryOpen] = useState(false)
  const [lastRequestId, setLastRequestId] = useState<number | null>(null)
  // D7: 批量 OCR 进度
  const [batch, setBatch] = useState<BatchProgress | null>(null)
  const [batchFiles, setBatchFiles] = useState<File[]>([])
  const [singleFileName, setSingleFileName] = useState('')
  const [batchErr, setBatchErr] = useState('')
  // N154: 入口 D 整本導入（NDL PID）
  const [importPid, setImportPid] = useState('')
  const [importLimit, setImportLimit] = useState('')
  const [importStart, setImportStart] = useState('')
  const [importJob, setImportJob] = useState<BookImportProgress | null>(null)
  const [importErr, setImportErr] = useState('')
  const [importResult, setImportResult] = useState<BookImportResult | null>(null)
  const [importScreen, setImportScreen] = useState(0)
  // N163: 认证/配额状态
  const [authUser, setAuthUser] = useState<AuthUser | null>(null)
  const [registrationOpen, setRegistrationOpen] = useState(true)  // N168 N1: 注册开关（false 时隐藏新規登録 tab）
  const [authBusy, setAuthBusy] = useState(false)
  const [authErr, setAuthErr] = useState('')
  const [authMsg, setAuthMsg] = useState('')          // 通用成功/提示（注册/验证/找回，不暴露邮箱是否存在）
  const [authTab, setAuthTab] = useState<'login' | 'register' | 'verify' | 'forgot' | 'reset'>('login')
  const [regEmail, setRegEmail] = useState('')
  const [regPassword, setRegPassword] = useState('')
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [verifyToken, setVerifyToken] = useState('')
  const [forgotEmail, setForgotEmail] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [resetPassword, setResetPassword] = useState('')
  const [quota, setQuota] = useState<QuotaStatus | null>(null)
  // N167: 账号面板开合（纯 UI 状态；认证状态机与请求逻辑未动）
  const [authOpen, setAuthOpen] = useState(false)
  const accountRef = useRef<HTMLDivElement>(null)
  const accountIconRef = useRef<HTMLButtonElement>(null)

  function scrollToId(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function sendToHakubun() {
    setErrMsg('')
    setHakubun(inputText.trim())
    // N196: 送ったら白文欄へ自動スクロール
    requestAnimationFrame(() => scrollToId('hakubun-card'))
  }

  // N163：登出后清空前端私有历史/job 数据并回到访客视图（§6）。
  function resetClientViews() {
    setHistoryItems([])
    setHistoryOpen(false)
    setBatch(null)
    setBatchErr('')
    setBatchFiles([])
    setImportJob(null)
    setImportErr('')
    setImportResult(null)
    setImportScreen(0)
    setResult(null)
    setOcrNote('')
    setOcrImgUrl('')
  }

  // N163：会话初始状态（/api/auth/me + /api/quota；失败不阻塞访客流程）
  useEffect(() => {
    let cancelled = false
    async function boot() {
      const { user, registrationOpen: reg } = await fetchAuthState()
      if (cancelled) return
      setAuthUser(user)
      setRegistrationOpen(reg)
      const q = await fetchQuota()
      if (!cancelled) setQuota(q)
    }
    void boot()
    return () => { cancelled = true }
  }, [])

  // N163：会话期间定期刷新配额（UTC 日界线服务端判定，前端只展示）
  useEffect(() => {
    if (!authUser) return
    const timer = setInterval(() => { void fetchQuota().then(setQuota) }, 60 * 1000)
    return () => clearInterval(timer)
  }, [authUser])

  // N167：面板打开时——点面板与图标以外处、或按 Escape 即关闭。
  useEffect(() => {
    if (!authOpen) return
    function onPointerDown(e: PointerEvent) {
      if (!accountRef.current?.contains(e.target as Node)) setAuthOpen(false)
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setAuthOpen(false)
        accountIconRef.current?.focus()
      }
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [authOpen])

  // ---- N163：认证动作（注册/验证/登录/登出/找回/重置） ----

  // 注册：失败不丢输入（§6）；成功提示不暴露邮箱是否已注册（后端通用文案）
  async function doRegister() {
    setAuthBusy(true)
    setAuthErr('')
    setAuthMsg('')
    try {
      const res = await apiFetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: regEmail, password: regPassword }),
      })
      await res.json().catch(() => ({}))               // N167: 后端 message（中文）不显示，读完响应体即弃
      if (!res.ok) {
        // 输入保留：只报错，不清空 regEmail/regPassword
        setAuthErr(httpErrorMessage('register', res.status))
        return
      }
      setAuthMsg(MSG_REGISTERED)
      setRegPassword('')                       // 密码成功提交后清空，邮箱保留便于核对
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
  }

  // 验证：验证链接里的 token 提交给 /api/auth/verify；成功即登录（服务端发会话 cookie）
  async function doVerify() {
    setAuthBusy(true)
    setAuthErr('')
    setAuthMsg('')
    try {
      const res = await apiFetch('/api/auth/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: verifyToken }),
      })
      await res.json().catch(() => ({}))
      if (!res.ok) {
        setAuthErr(httpErrorMessage('verify', res.status))
        return                                // token 输入保留，便于重试
      }
      setAuthMsg(MSG_VERIFIED)
      const { user, registrationOpen: reg } = await fetchAuthState()
      setAuthUser(user)
      setRegistrationOpen(reg)
      const q = await fetchQuota()
      setQuota(q)
      setVerifyToken('')
      resetClientViews()                      // 会员视图：清空访客期私有数据
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
  }

  // 重新发送验证邮件（频率限制由后端按邮箱/IP 执行）；优先用注册表单已填邮箱
  async function doResend() {
    const email = regEmail.trim() || forgotEmail.trim()
    if (!email) {
      setAuthErr(ERR_RESEND_NO_EMAIL)
      return
    }
    setAuthBusy(true)
    setAuthErr('')
    try {
      const res = await apiFetch('/api/auth/verification/resend', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      })
      await res.json().catch(() => ({}))
      if (!res.ok) {
        setAuthErr(httpErrorMessage('resend', res.status))
        return
      }
      setAuthMsg(MSG_RESENT)
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
  }

  // 登录：未验证账号后端返回 403 提示查邮件；失败不丢输入
  async function doLogin() {
    setAuthBusy(true)
    setAuthErr('')
    setAuthMsg('')
    try {
      const res = await apiFetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      })
      await res.json().catch(() => ({}))
      if (!res.ok) {
        setAuthErr(httpErrorMessage('login', res.status))
        return
      }
      setAuthMsg(MSG_LOGGED_IN)
      const { user, registrationOpen: reg } = await fetchAuthState()
      setAuthUser(user)
      setRegistrationOpen(reg)
      const q = await fetchQuota()
      setQuota(q)
      resetClientViews()
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
  }

  // 登出：撤销服务端会话＋清前端私有数据＋回到访客视图
  async function doLogout() {
    setAuthBusy(true)
    setAuthErr('')
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' })
    } catch {
      // 登出请求失败也回到访客视图（前端私有数据清掉是本地义务）
    }
    setAuthUser(null)
    setAuthMsg(MSG_LOGGED_OUT)
    resetClientViews()
    const q = await fetchQuota()             // 访客配额（按网络 IP 共享）
    setQuota(q)
    setLoginEmail('')
    setLoginPassword('')
    setAuthBusy(false)
  }

  // 找回密码：对存在/不存在邮箱后端返回相同文案，不暴露邮箱是否存在
  async function doForgot() {
    setAuthBusy(true)
    setAuthErr('')
    setAuthMsg('')
    try {
      const res = await apiFetch('/api/auth/password/forgot', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: forgotEmail }),
      })
      await res.json().catch(() => ({}))
      if (!res.ok) {
        setAuthErr(httpErrorMessage('forgot', res.status))
        return
      }
      setAuthMsg(MSG_FORGOT)
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
  }

  // 重置密码：成功后服务端撤销全部会话，需重新登录
  async function doReset() {
    setAuthBusy(true)
    setAuthErr('')
    setAuthMsg('')
    try {
      const res = await apiFetch('/api/auth/password/reset', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: resetToken, password: resetPassword }),
      })
      await res.json().catch(() => ({}))
      if (!res.ok) {
        setAuthErr(httpErrorMessage('reset', res.status))
        return
      }
      setAuthMsg(MSG_RESET)
      setAuthUser(null)
      setResetToken('')
      setResetPassword('')
      const q = await fetchQuota()
      setQuota(q)
    } catch {
      setAuthErr(NETWORK_ERROR)
    } finally {
      setAuthBusy(false)
    }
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
      const res = await apiFetch('/api/ocr', { method: 'POST', body: fd })
      const data: OcrResult = await res.json()
      if (data.status === 'ok' && data.hakubun) {
        setHakubun(data.hakubun)
        setOcrHakubun(data.hakubun)                     // 纠错基线
        setOcrImgUrl(URL.createObjectURL(file))         // 行对照用原图
        setOcrNote(
          `${OCR_DONE_PREFIX}（${data.line_count ?? '?'} 行）。認識した白文を下の欄に反映しました。修正してから「訓読」を押してください。${DISCLAIMER}`,
        )
      } else {
        // N167: 失败理由（后端 note 为中文）不上屏——HTTP 错误按状态，业务状态按状态码取日语
        setOcrNote(res.ok ? (OCR_STATUS_LABEL[data.status] ?? OCR_FAILED) : httpErrorMessage('ocr', res.status))
      }
    } catch {
      setOcrNote(NETWORK_ERROR)
    } finally {
      setOcrBusy(false)
    }
  }

  async function runKundoku() {
    const text = hakubun.trim()
    if (!text) {
      setErrMsg('白文が空です。漢文を貼り付けるか、画像をアップロードするか、直接入力してください。')
      return
    }
    setBusy(true)
    setBusySec(0)
    setErrMsg('')
    // N198: 無期限の「訓読中…」を防ぐ。サーバ側予算は最悪でも
    // hentai 直列 120+120 秒のため、260 秒で打ち切って再試行を促す。
    const ctrl = new AbortController()
    const abortTimer = setTimeout(() => ctrl.abort(), 260_000)
    const tickTimer = setInterval(() => setBusySec((v) => v + 1), 1000)
    try {
      const res = await apiFetch('/api/kundoku', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: ctrl.signal,
        body: JSON.stringify({
          text,
          ocr_hakubun: ocrHakubun,
          prev_request_id: lastRequestId,
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (res.status === 401) {
        // N163: 401 刷新登录状态并给登录/注册入口（入口常驻 header）
        const { user, registrationOpen: reg } = await fetchAuthState()
        setAuthUser(user)
        setRegistrationOpen(reg)
        setErrMsg('この機能を利用するにはログインが必要です（訪問者の方も、下の白文の訓読はそのままご利用いただけます）。')
        return
      }
      if (!res.ok) {
        setResult(null)
        if (res.status === 429 && data.detail && typeof data.detail === 'object') {
          // N163: 429 展示服务端重置时刻与本次字符数；不自动重试、不清空输入
          const d = data.detail as QuotaExceededDetail
          const requested = d.requested ?? '?'
          const reset = d.reset_at ? `${fmtLocalTime(d.reset_at)}（現地時間）` : 'UTC 0 時'
          setErrMsg(
            `本日の文字数上限に達しました（今回 ${requested} 字／上限 ${d.limit ?? '?'} 字・1 日あたり）。` +
            `上限は ${reset}にリセットされます。` +
            // N167: 会员（服务端已按 70000/日 计）不再提示登录；访客保留原有的登录提示
            (quota?.subject_type === 'user'
              ? '白文を修正して明日以降にお試しください。'
              : '白文を修正して明日以降にお試しいただくか、会員アカウントでログインしてください。'),
          )
          const q = await fetchQuota()
          setQuota(q)
        } else {
          setErrMsg(httpErrorMessage('kundoku', res.status))
        }
        return
      }
      // N168 167-2: 训读成功（200）后立即刷新配额，纵向配额条即时更新（仅此一处新增请求）
      const q = await fetchQuota()
      setQuota(q)
      if (data.text_type === 'hentai') {
        // N170: 変体漢文・万葉仮名——kakikudashi 为原文直出，
        // ③現代語訳/④語釈 上屏；红字说明未做訓読转换。
        setResult(data as KundokuResult)
        if (data.request_id) setLastRequestId(data.request_id)
        setErrMsg(HENTAI_NOTE + DISCLAIMER)
      } else if (data.text_type === 'kana') {
        // N169: 假名/訓読体文本也进 result——kakikudashi 为原文直出，
        // ③現代語訳/④語釈 上屏；红字说明不适用漢文訓読（未做訓読转换）。
        setResult(data as KundokuResult)
        if (data.request_id) setLastRequestId(data.request_id)
        // 后端 note（中文）不上屏——按返回形状区分三种情形：
        // ① 无返り点且 kakikudashi 与原文相同＝无尾段的假名/訓読体（N169：不转换、原文直出＋現代語訳/語釈）
        // ② 有返り点＝剥注记后对末段重新訓読
        // ③ 无返り点但 kakikudashi 只是尾段＝N84 短尾段原样直出（不能用「有无 kakikudashi」判，N169 起三者都非空）
        const hasKaeriten = !!(data.kaeriten_text_raw || data.kaeriten_text)
        const note = !hasKaeriten && data.kakikudashi === data.hakubun
          ? KANA_NOTE
          : hasKaeriten
            ? KANA_RUBY_KUNDOKU_NOTE
            : KANA_RUBY_PASSTHROUGH_NOTE
        setErrMsg(note + DISCLAIMER)
      } else {
        setResult(data)
        if (data.request_id) setLastRequestId(data.request_id)
        setErrMsg('')
      }
      // N196: 結果が出たら出力欄へ自動スクロール
      requestAnimationFrame(() => scrollToId('output-pane'))
    } catch (e) {
      setResult(null)
      setErrMsg(e instanceof DOMException && e.name === 'AbortError'
        ? '応答が長くかかりすぎたため打ち切りました。時間をおいて再度お試しください。'
        : NETWORK_ERROR)
    } finally {
      clearTimeout(abortTimer)
      clearInterval(tickTimer)
      setBusy(false)
    }
  }

  // D7: 批量 OCR——提交后台作业后轮询进度，进度条按 done/total 走
  async function runBatchOcr() {
    if (batchFiles.length === 0) {
      setBatchErr('画像を 1 枚以上選択してください。')
      return
    }
    setBatchErr('')
    setBatch(null)
    setOcrNote('')
    try {
      const fd = new FormData()
      for (const f of batchFiles) fd.append('files', f)
      const res = await apiFetch('/api/ocr/batch/async', { method: 'POST', body: fd })
      const data = await res.json()
      if (!res.ok) {
        setBatchErr(httpErrorMessage('batch', res.status))
        return
      }
      await pollBatch(data.job_id)
    } catch {
      setBatchErr(NETWORK_ERROR)
    }
  }

  async function pollBatch(jobId: string) {
    const started = Date.now()
    // 首次加载模型要几十秒，轮询上限放到 15 分钟（20 张图实测约 8 分钟）
    while (Date.now() - started < 15 * 60 * 1000) {
      try {
        const r = await apiFetch(`/api/ocr/batch/${jobId}`)
        if (!r.ok) {
          await r.json().catch(() => ({}))
          setBatchErr(httpErrorMessage('batch', r.status))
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
            setOcrNote(`${BATCH_OCR_DONE_PREFIX}：${ok}／${s.total} 枚を処理し、所要 ${s.elapsed_sec} 秒でした。認識した白文を下の欄に反映しました。修正してから「訓読」を押してください。${DISCLAIMER}`)
          } else if (s.status === 'error') {
            setBatchErr(BATCH_OCR_FAILED)     // N167: 后端 s.error 原文不上屏
          }
          return
        }
      } catch {
        setBatchErr('進捗の取得が中断されました。しばらくしてから再度お試しください。')
        return
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    setBatchErr('進捗の待機が 15 分を超えました。処理はサーバー側で続いている可能性があります。')
  }

  // N154: 入口 D——整本導入。提交 NDL PID，后台 OCR+訓読，轮询进度（形態照入口 C）。
  async function runBookImport() {
    const pid = importPid.trim()
    if (!pid || !/^\d+$/.test(pid)) {
      setImportErr('PID は数字のみで入力してください。')
      return
    }
    setImportErr('')
    setImportJob(null)
    setImportResult(null)
    setImportScreen(0)
    const limit = importLimit.trim() === '' ? 0 : Number(importLimit)
    const start = importStart.trim() === '' ? 0 : Number(importStart)
    if (!Number.isInteger(limit) || limit < 0 || !Number.isInteger(start) || start < 0) {
      setImportErr('limit／start は 0 以上の整数で入力してください（空欄なら全巻／最初から）。')
      return
    }
    try {
      const res = await apiFetch('/api/books/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pid, limit, start }),
      })
      const data = await res.json().catch(() => ({}))
      if (res.status !== 202 && !res.ok) {
        setImportErr(httpErrorMessage('import', res.status))
        return
      }
      if (!data.job_id) {
        setImportErr(GENERIC_ERROR)
        return
      }
      await pollBookImport(data.job_id)
    } catch {
      setImportErr(NETWORK_ERROR)
    }
  }

  async function pollBookImport(jobId: string) {
    const started = Date.now()
    // 整本页数多（OCR+訓読逐页），轮询上限放到 30 分钟
    while (Date.now() - started < 30 * 60 * 1000) {
      try {
        const r = await apiFetch(`/api/books/import/${jobId}`)
        if (!r.ok) {
          await r.json().catch(() => ({}))
          setImportErr(httpErrorMessage('import', r.status))
          return
        }
        const s: BookImportProgress = await r.json()
        setImportJob(s)
        if (s.status === 'done') {
          await loadBookImportResult(jobId)
          return
        }
        if (s.status === 'error') {
          setImportErr(BOOK_IMPORT_FAILED)    // N167: 后端 s.error 原文不上屏
          return
        }
        if (s.status === 'cancelled') {
          return
        }
      } catch {
        setImportErr('進捗の取得が中断されました。しばらくしてから再度お試しください。')
        return
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    setImportErr('進捗の待機が 30 分を超えました。処理はサーバー側で続いている可能性があります。')
  }

  async function loadBookImportResult(jobId: string) {
    try {
      const r = await apiFetch(`/api/books/import/${jobId}/result`)
      if (!r.ok) {
        await r.json().catch(() => ({}))
        setImportErr(httpErrorMessage('import', r.status))
        return
      }
      const data: BookImportResult = await r.json()
      setImportResult(data)
      setImportScreen(0)
    } catch {
      setImportErr('結果の取得が中断されました。しばらくしてから再度お試しください。')
    }
  }

  async function cancelBookImport() {
    const jobId = importJob?.job_id
    if (!jobId) return
    try {
      await apiFetch(`/api/books/import/${jobId}/cancel`, { method: 'POST' })
    } catch {
      setImportErr('キャンセルできませんでした。しばらくしてから再度お試しください。')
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
      const res = await apiFetch('/api/export/epub', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: importResult.title || '漢文 書き下し', chapters }),
      })
      if (!res.ok) {
        await res.json().catch(() => ({}))
        setImportErr(httpErrorMessage('epub', res.status))
        return
      }
      saveBlob(await res.blob(), 'kundoku_book_' + (importResult.pid || 'book') + '_' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-') + '.epub')
    } catch {
      setImportErr(NETWORK_ERROR)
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
    parts.push('【現代語訳】\n' + ((result.modern || '（現代語訳なし）') as string).trim())
    if (result.glossary.length > 0) {
      parts.push('【語釈】\n' + result.glossary.map((g) => `${g.word}（${g.reading || ''}）：${g.meaning}`).join('\n'))
    }
    parts.push('— ' + DISCLAIMER)
    return parts.join('\n\n')
  }

  async function copyResult() {
    try {
      await navigator.clipboard.writeText(resultAsText())
      setErrMsg('クリップボードにコピーしました。')
    } catch {
      setErrMsg('コピーできませんでした（ブラウザーの許可設定をご確認ください）。')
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
      const res = await apiFetch(`/api/export/epub?ids=${rid}`)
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
      const res = await apiFetch('/api/export/epub', {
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
      const res = await apiFetch('/api/history?limit=20')
      const data = await res.json()
      setHistoryItems(data.items || [])
      setHistoryOpen(true)
    } catch {
      setErrMsg('履歴を取得できませんでした。しばらくしてから再度お試しください。')
    }
  }

  function restoreHistory(item: HistoryItem) {
    setHakubun(item.hakubun)
    if (item.kakikudashi) {
      setResult({
        hakubun: item.hakubun,
        kaeriten_text: item.kaeriten_text || '',
        kakikudashi: item.kakikudashi,
        modern: item.modern || '',
        glossary: item.glossary || [],
        request_id: item.id,
      })
      setLastRequestId(item.id)
    }
    setErrMsg('')
  }

  // N167: 竖排条／页脚小字的文案与 title
  const quotaText = quotaStripText(quota)
  const quotaDetail = quotaDetailText(quota, Boolean(authUser))

  return (
    <div className="layout">
      <header className="header">
        {/* N167: 账号区——右上角一行：会员显示邮箱；访客显示「ログイン / 登録」入口；右端图标开合面板 */}
        <div className="account-area" ref={accountRef}>
          {/* N181: 额度横排在登录/注册按钮左侧 */}
          <span className="quota-inline" title={quotaDetail}>{quotaText}</span>
          {authUser ? (
            <span className="auth-user" title={authUser.email}>{authUser.email}</span>
          ) : (
            <button className="ghost small" onClick={() => { setAuthTab('login'); setAuthOpen(true) }}>
              ログイン / 登録
            </button>
          )}
          <button
            className="account-icon"
            ref={accountIconRef}
            title="アカウント"
            aria-label={authUser ? `アカウント：${authUser.email}` : 'アカウント'}
            aria-haspopup="dialog"
            aria-expanded={authOpen}
            onClick={() => setAuthOpen((o) => !o)}
          >
            {/* inline SVG 人形图标（不引入图标库） */}
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <circle cx="12" cy="7.5" r="4.25" />
              <path d="M3.5 20.5c0-4.4 3.8-7 8.5-7s8.5 2.6 8.5 7z" />
            </svg>
          </button>
          {/* N167: 账号面板（下拉卡片）——默认收起、不占布局空间；点外部／Escape／关闭钮／再点图标均可关 */}
          {authOpen && (
            <section className="card auth-card auth-popover" role="dialog" aria-label="アカウント">
              <button className="auth-close" aria-label="閉じる" title="閉じる" onClick={() => setAuthOpen(false)}>×</button>
              <h2>アカウント</h2>

              {authUser ? (
                // 会员：邮箱＋登出（登出入口在面板内）
                <div className="auth-member">
                  <p className="auth-user">
                    {authUser.email}
                    {authUser.status === 'unverified' && <em className="warn">（メール未確認のため、1 日の文字数上限は訪問者と同じです）</em>}
                  </p>
                  <button className="ghost" onClick={doLogout} disabled={authBusy}>ログアウト</button>
                </div>
              ) : (
                <>
                  <div className="auth-tabs">
                    <button className={authTab === 'login' ? 'active' : 'ghost small'} onClick={() => setAuthTab('login')}>ログイン</button>
                    {/* N168 N1: 注册关闭时隐藏新規登録 tab（ログイン/メール確認/再発行 保留） */}
                    {registrationOpen && (
                      <button className={authTab === 'register' ? 'active' : 'ghost small'} onClick={() => setAuthTab('register')}>新規登録</button>
                    )}
                    <button className={authTab === 'verify' ? 'active' : 'ghost small'} onClick={() => setAuthTab('verify')}>メール確認</button>
                    <button className={authTab === 'forgot' ? 'active' : 'ghost small'} onClick={() => setAuthTab('forgot')}>パスワード再発行</button>
                    <button className={authTab === 'reset' ? 'active' : 'ghost small'} onClick={() => setAuthTab('reset')}>パスワード再設定</button>
                  </div>

                  {authTab === 'register' && registrationOpen && (
                    <div className="auth-form">
                        <p className="muted small">登録後、お送りする確認メールのリンクを開くと会員になります。確認が済むまでは、訪問者と同じ 1 日の文字数上限が適用されます。</p>
                      <input
                        type="email"
                        value={regEmail}
                        onChange={(e) => setRegEmail(e.target.value)}
                        placeholder="メールアドレス"
                        autoComplete="email"
                      />
                      <input
                        type="password"
                        value={regPassword}
                        onChange={(e) => setRegPassword(e.target.value)}
                        placeholder="パスワード（12〜128 文字）"
                        autoComplete="new-password"
                      />
                      <div className="row">
                        <button onClick={doRegister} disabled={authBusy || !regEmail.trim() || regPassword.length < 12}>
                          {authBusy ? '送信中…' : '登録する'}
                        </button>
                        <button className="ghost" onClick={doResend} disabled={authBusy}>確認メールを再送</button>
                      </div>
                    </div>
                  )}

                  {authTab === 'login' && (
                    <div className="auth-form">
                      <input
                        type="email"
                        value={loginEmail}
                        onChange={(e) => setLoginEmail(e.target.value)}
                        placeholder="メールアドレス"
                        autoComplete="email"
                      />
                      <input
                        type="password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="パスワード"
                        autoComplete="current-password"
                      />
                      <div className="row">
                        <button onClick={doLogin} disabled={authBusy || !loginEmail.trim() || !loginPassword}>
                          {authBusy ? 'ログイン中…' : 'ログイン'}
                        </button>
                        <button className="ghost" onClick={() => setAuthTab('forgot')} disabled={authBusy}>パスワードをお忘れの方</button>
                      </div>
                    </div>
                  )}

                  {authTab === 'verify' && (
                    <div className="auth-form">
                      <p className="muted small">確認メール内のリンクを開くか、リンクの token= 以降をコピーして下の欄に貼り付けてください。確認が完了すると自動的にログインします。</p>
                      <input
                        type="text"
                        value={verifyToken}
                        onChange={(e) => setVerifyToken(e.target.value)}
                        placeholder="確認トークン（確認リンクの token= の後ろの部分）"
                      />
                      <div className="row">
                        <button onClick={doVerify} disabled={authBusy || !verifyToken.trim()}>
                          {authBusy ? '確認中…' : '確認する'}
                        </button>
                        <button className="ghost" onClick={doResend} disabled={authBusy}>確認メールを再送</button>
                      </div>
                    </div>
                  )}

                  {authTab === 'forgot' && (
                    <div className="auth-form">
                      <p className="muted small">登録済みのメールアドレスを入力してください。確認済みのアカウントであれば、再設定用リンク（30 分間有効）をお送りします。</p>
                      <input
                        type="email"
                        value={forgotEmail}
                        onChange={(e) => setForgotEmail(e.target.value)}
                        placeholder="メールアドレス"
                        autoComplete="email"
                      />
                      <div className="row">
                        <button onClick={doForgot} disabled={authBusy || !forgotEmail.trim()}>
                          {authBusy ? '送信中…' : '再設定用リンクを送信'}
                        </button>
                      </div>
                    </div>
                  )}

                  {authTab === 'reset' && (
                    <div className="auth-form">
                      <p className="muted small">再設定用メールに記載のトークンと、新しいパスワード（12〜128 文字）を入力してください。再設定後は、すべての端末で再度ログインが必要になります。</p>
                      <input
                        type="text"
                        value={resetToken}
                        onChange={(e) => setResetToken(e.target.value)}
                        placeholder="再設定トークン"
                      />
                      <input
                        type="password"
                        value={resetPassword}
                        onChange={(e) => setResetPassword(e.target.value)}
                        placeholder="新しいパスワード（12〜128 文字）"
                        autoComplete="new-password"
                      />
                      <div className="row">
                        <button onClick={doReset} disabled={authBusy || !resetToken.trim() || resetPassword.length < 12}>
                          {authBusy ? '再設定中…' : 'パスワードを再設定'}
                        </button>
                      </div>
                    </div>
                  )}
                </>
              )}

              {authErr && <p className="error">{authErr}</p>}
              {authMsg && <p className="auth-msg">{authMsg}</p>}
            </section>
          )}
        </div>

        <h1>訓読帖</h1>
        <p className="hero-tagline">史料の漢文を、訓読の初稿に。</p>
        <p className="hero-sub">返り点・書き下し文・現代語訳・語釈を一度に。変体漢文・候文・くずし字にも対応。貼って訓読は登録なしで。一冊まるごと取り込みは登録で一冊分。</p>
        {engine === 'loading' && <p className="warn engine-status">訓読エンジンを読み込み中…（初回は約 10〜30 秒かかります。完了後すぐに訓読できます）</p>}
        {engine === 'failed' && <p className="error engine-status">訓読エンジンを準備できませんでした。しばらくしてからページを再読み込みしてください。</p>}
      </header>

      <div className="left-pane">
        <section className="card">
          <h2>入力</h2>
          <div className="entries">
            <div className="entry entry-primary">
              <h3>漢文を貼るだけ</h3>
              <p className="muted small">過去問の漢文も、史料の変体漢文・候文も、そのまま貼ってください。</p>
              <div className="example-chips">
                <button type="button" className="chip" onClick={() => setInputText('子曰、學而時習之、不亦説乎。有朋自遠方來、不亦樂乎。人不知而不慍、不亦君子乎。')}>論語・学而</button>
                <button type="button" className="chip" onClick={() => setInputText('天將降大任於是人也、必先苦其心志、勞其筋骨、餓其體膚、空乏其身、行拂亂其所爲、所以動心忍性、曾益其所不能。')}>孟子・告子下</button>
                <button type="button" className="chip" onClick={() => setInputText('治承四年八月十七日、源頼朝伊豆國に於て兵を擧ぐ。北條時政以下、相模武藏の勇士馳せ參ずる者多しと云々。')}>吾妻鏡（変体漢文）</button>
                <button type="button" className="chip" onClick={() => setInputText('御機嫌能く御座候哉、恐悦至極に存じ候。然らば來月上旬、御出陣の由承り候間、拙者も供奉仕るべく候。')}>戦国候文</button>
                <button type="button" className="chip" onClick={() => { const el = document.getElementById('entry-book') as HTMLDetailsElement | null; if (el) { el.open = true; el.scrollIntoView({ behavior: 'smooth', block: 'center' }) } }}>NDL の古籍を一冊 EPUB に ↓</button>
              </div>
              <textarea
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={'例：王顧左右而言他'}
                rows={5}
              />
              <button onClick={sendToHakubun} disabled={!inputText.trim()}>
                → 白文へ送る
              </button>
            </div>
            <details className="entry capability">
              <summary>くずし字 OCR — 史料画像から白文へ</summary>
              <label className="filepick">
                <span className="filepick-btn">ファイルを選択</span>
                <span className="muted small">{singleFileName || '選択されていません'}</span>
                <input
                  type="file"
                  accept="image/*"
                  hidden
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) { setSingleFileName(f.name); void handleUpload(f) }
                  }}
                  disabled={ocrBusy}
                />
              </label>
              {ocrBusy && <p className="muted">OCR 処理中…（初回はモデルの読み込みがあるため、しばらくお待ちください）</p>}
              {ocrNote && <p className={ocrNote.startsWith(OCR_DONE_PREFIX) || ocrNote.startsWith(BATCH_OCR_DONE_PREFIX) ? 'muted' : 'warn'}>{ocrNote}</p>}
            </details>
            <details className="entry capability">
              <summary>一括 OCR — 複数ページをまとめて（講義・翻刻作業に）</summary>
              <label className="filepick">
                <span className="filepick-btn">ファイルを選択（複数可）</span>
                <span className="muted small">{batchFiles.length > 0 ? `${batchFiles.length} 枚選択中` : '選択されていません'}</span>
                <input
                  type="file"
                  accept="image/*"
                  multiple
                  hidden
                  onChange={(e) => {
                    setBatchFiles(Array.from(e.target.files ?? []))
                    setBatch(null)
                    setBatchErr('')
                  }}
                  disabled={batch !== null && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued')}
                />
              </label>
              <div className="row">
                <button
                  onClick={runBatchOcr}
                  disabled={batchFiles.length === 0 || (batch !== null && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued'))}
                >
                  {batch && (batch.status === 'running' || batch.status === 'loading' || batch.status === 'queued')
                    ? '一括認識中…'
                    : `一括認識（${batchFiles.length} 枚）`}
                </button>
                {batch && batch.status === 'running' && (
                  <button className="ghost" onClick={() => void apiFetch(`/api/ocr/batch/${batch.job_id}/cancel`, { method: 'POST' })}>
                    キャンセル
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
                    {STATUS_LABEL[batch.status] ?? '状態不明'}　
                    {batch.done}/{batch.total} 枚（{batch.percent}%）
                    {batch.phase ? `　·　${PHASE_LABEL[batch.phase] ?? batch.phase} ${batch.phase_done}/${batch.phase_total}` : ''}
                    {`　·　${batch.elapsed_sec} 秒`}
                  </p>
                  {batch.current_file && <p className="muted small">現在：{batch.current_file}</p>}
                  {batch.results.length > 0 && (
                    <ul className="batchresults">
                      {batch.results.map((x, i) => (
                        <li key={i} className={x.status === 'ok' ? '' : 'warn'}>
                          {x.file} — {x.status === 'ok' ? `${x.line_count ?? '?'} 行／${x.elapsed_sec ?? '?'} 秒` : (OCR_ITEM_LABEL[x.status] ?? '処理できませんでした')}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {batchErr && <p className="error">{batchErr}</p>}
            </details>
            {/* 入口 D：整本导入（NDL PID） */}
            <details className="entry capability" id="entry-book">
              <summary>一冊まるごと取り込み — NDL の古籍を縦書き EPUB に（登録で一冊分）</summary>
              <div className="row" style={{ gap: '8px', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                <div style={{ flex: '1 1 100%', minWidth: '0' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>NDL 資料 PID（数字のみ）</label>
                  <input
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    value={importPid}
                    onChange={(e) => setImportPid(e.target.value)}
                    placeholder="例：9973821"
                    style={{ width: '100%', padding: '8px', fontSize: '1rem', border: '1px solid #bbb', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                  {importPid.trim() !== '' && !/^\d+$/.test(importPid.trim()) && (
                    <p className="error" style={{ margin: '4px 0 0' }}>PID は数字のみで入力してください（例：9973821）。</p>
                  )}
                </div>
                <div style={{ flex: '1 1 0', minWidth: '0' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>limit（任意）</label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={importLimit}
                    onChange={(e) => setImportLimit(e.target.value)}
                    placeholder="空欄＝全巻"
                    style={{ width: '100%', padding: '8px', fontSize: '1rem', border: '1px solid #bbb', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                </div>
                <div style={{ flex: '1 1 0', minWidth: '0' }}>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: '#666', marginBottom: '2px' }}>start（任意）</label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={importStart}
                    onChange={(e) => setImportStart(e.target.value)}
                    placeholder="空欄＝最初から"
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
                    ? '取り込み中…'
                    : '取り込み'}
                </button>
                {importJob && importJob.status === 'running' && (
                  <button className="ghost" onClick={cancelBookImport}>
                    キャンセル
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
                    {BOOK_IMPORT_STATUS_LABEL[importJob.status] ?? '状態不明'}　
                    {importJob.done}/{importJob.total} ページ（{importJob.percent}%）
                    {importJob.current_page > 0 ? `　·　現在のページ：${importJob.current_page}` : ''}
                  </p>
                  {importJob.pages.length > 0 && (
                    <ul className="batchresults">
                      {importJob.pages.map((x, i) => (
                        <li key={i} className={x.status === 'ok' ? '' : 'warn'}>
                          {x.page} ページ目 — {x.status === 'ok' ? `${x.line_count ?? '?'} 行` : (OCR_ITEM_LABEL[x.status] ?? '処理できませんでした')}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {importErr && <p className="error">{importErr}</p>}
            </details>
          </div>
        </section>

        <section className="card" id="hakubun-card">
          <h2>白文（編集可）</h2>
          <textarea
            value={hakubun}
            onChange={(e) => setHakubun(e.target.value)}
            placeholder={'OCR や貼り付けで得た白文がここに表示されます。修正してから「訓読」を押してください。'}
            rows={6}
          />
          <div className="row">
            <button onClick={runKundoku} disabled={busy || !hakubun.trim()}>
              {busy ? `訓読中…（${busySec}秒${busySec >= 20 ? '・LLM応答待ち' : ''}）` : '訓読'}
            </button>
            <button className="ghost" onClick={loadHistory}>履歴（前の結果を呼び出す）</button>
          </div>
          {errMsg && <p className="error">{errMsg}</p>}
        </section>

        {/* NIGHT7: 行別対照（OCR ↔ 手改） */}
        {ocrLines.length > 0 && (
          <section className="card">
            <h2>行別対照（修正した行は強調表示されます。訓読は送信したテキストのみ再計算します）</h2>
            <div className="linecompare">
              <div className="imgcol">
                {ocrImgUrl && <img src={ocrImgUrl} alt="元画像" />}
              </div>
              <div className="linescol">
                {curLines.map((line, idx) => {
                  const orig = ocrLines[idx] ?? ''
                  const changed = line !== orig
                  return (
                    <div key={idx} className={'linerow' + (changed ? ' changed' : '')}>
                      <span className="lineno">{idx + 1}</span>
                      <span className="origline">{orig || '（新しい行）'}</span>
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
                {curLines.length === 0 && <p className="muted">白文が空です。</p>}
              </div>
            </div>
          </section>
        )}

        {/* NIGHT7: 历史翻回 */}
        {historyOpen && (
          <section className="card">
            <h2>履歴（直近 20 件。選ぶと前の結果を呼び出します）</h2>
            <ul className="historylist">
              {historyItems.map((h) => (
                <li key={h.id}>
                  <button className="ghost small" onClick={() => restoreHistory(h)}>
                    #{h.id} {h.created_at} — {h.hakubun.slice(0, 24)}…
                  </button>
                </li>
              ))}
              {historyItems.length === 0 && <li className="muted">まだ記録がありません。</li>}
            </ul>
          </section>
        )}
      </div>

      <section className="card output-pane" id="output-pane">
        <h2>出力</h2>
        <div className="row export-row">
          <button className="ghost" onClick={copyResult} disabled={!result}>コピー</button>
          <button className="ghost" onClick={downloadTxt} disabled={!result}>txt をダウンロード</button>
          <button className="ghost" onClick={() => void downloadEpub()} disabled={!result?.request_id}>EPUB 出力</button>
          <button className="ghost" onClick={() => void downloadEpubRaw()} disabled={!hakubun.trim()}>白文 EPUB</button>
          <button className="ghost" onClick={printResult} disabled={!result}>印刷</button>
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
            <pre className="placeholder">{result?.modern || '訓読すると、ここに現代語訳が表示されます。'}</pre>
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
              <pre className="placeholder">訓読すると、ここに語釈が表示されます。</pre>
            )}
            <p className="muted small">{DISCLAIMER}</p>
          </div>
        </div>
      </section>

      {/* N154: 整本導入结果——分页显示（每屏 5 页） */}
      {importResult && importResult.pages.length > 0 && (
        <section className="card import-result-section">
          <h2>取り込み結果：{importResult.title || '書名不明'}（PID: {importResult.pid}）</h2>
          <div className="row export-row" style={{ marginBottom: '10px' }}>
            <button className="ghost" onClick={downloadBookEpub} disabled={!importResult.pages.length}>
              一冊分の EPUB
            </button>
            <span className="muted small" style={{ alignSelf: 'center', marginLeft: '12px' }}>
              全 {importResult.pages.length} ページ／成功 {importResult.summary.ok}／スキップ {importResult.summary.skip}
            </span>
          </div>
          <div className="importpages" style={{ minWidth: 0 }}>
            {importResult.pages.slice(importScreen * BOOK_PAGES_PER_SCREEN, (importScreen + 1) * BOOK_PAGES_PER_SCREEN).map((page) => (
              <div key={page.page} className="importpage-card" style={{ minWidth: 0, overflowX: 'hidden' }}>
                <div className="out">
                  <h3>{page.page} ページ目</h3>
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
                前へ
              </button>
              <span className="muted" style={{ fontSize: '0.9rem' }}>
                {importScreen + 1}／{Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN)} 画面
              </span>
              <button className="ghost" onClick={() => setImportScreen(s => Math.min(Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN) - 1, s + 1))} disabled={importScreen >= Math.ceil(importResult.pages.length / BOOK_PAGES_PER_SCREEN) - 1}>
                次へ
              </button>
            </div>
          )}
          {importErr && <p className="error">{importErr}</p>}
        </section>
      )}

      {/* N167: <720px 时竖排条隐藏，额度改为页脚小字（通栏格，在流内，不遮挡任何区域） */}

      {/* N177: 出典・再読文字対応・訓読初稿の注記（quota-footer 同様の通栏フッター小字・在流内） */}
      <footer
        className="muted small"
        style={{ gridColumn: '1 / -1', marginTop: '8px', textAlign: 'center', lineHeight: 1.6, opacity: 0.85 }}
      >
        OCRエンジン：国立国会図書館 ndl-lab/ndlkotenocr-lite（CC BY 4.0）
        <br />再読文字（未・将・当・応・須・宜・蓋）は基本形に対応しています（文脈により読みが異なる場合があります）
        <br />
        <button type="button" onClick={() => setTourOpen(true)}>使い方</button>
        {' / '}
        <button type="button" onClick={() => setLegalView(legalView === 'privacy' ? 'none' : 'privacy')}>プライバシーポリシー</button>
        {' / '}
        <button type="button" onClick={() => setLegalView(legalView === 'terms' ? 'none' : 'terms')}>利用規約</button>
      </footer>
      {legalView === 'privacy' && <PrivacyPolicy />}
      {legalView === 'terms' && <TermsOfUse />}
      <TourGuide open={tourOpen} onClose={() => setTourOpen(false)} />
    </div>
  )
}
