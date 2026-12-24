import { useCallback, useEffect, useState } from 'react'

// N200: 初回訪問向け使い方ガイド（product tour）。外部依存なしの自前実装
// （NEC はオフラインで npm install できないため driver.js 等は使わない）。
// 遮罩 + 高亮框（box-shadow でくり抜き）+ 説明カードを順に表示する。
// 文案は首屏と同口径：貼って訓読は登録なし、一冊取り込みは登録で一冊分。

export const TOUR_DONE_KEY = 'kundokucho-tour-done'

interface TourStep {
  selector: string
  title: string
  body: string
}

const STEPS: TourStep[] = [
  {
    selector: '.entry-primary',
    title: '漢文を貼るだけ',
    body: '過去問の漢文も、史料の変体漢文・候文も、そのまま貼ってください。貼って訓読は登録なしで使えます。',
  },
  {
    selector: '.example-chips',
    title: 'まずは例文で',
    body: '論語・孟子・吾妻鏡・戦国候文の例文を用意しています。押すと入力欄に入ります。',
  },
  {
    selector: '#output-pane',
    title: '結果は四つ並びます',
    body: '返り点・書き下し文・現代語訳・語釈が一度に出ます。AI による下書きですので、原文と専門的な判断を優先してください。',
  },
  {
    selector: '#entry-book',
    title: '一冊まるごと取り込み',
    body: 'NDL デジタルコレクションの古籍を、縦書き EPUB にして一冊分取り込めます。こちらは登録で一冊分です。',
  },
]

interface Rect { top: number; left: number; width: number; height: number }

export function TourGuide({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [step, setStep] = useState(0)
  const [rect, setRect] = useState<Rect | null>(null)

  const finish = useCallback(() => {
    try { localStorage.setItem(TOUR_DONE_KEY, '1') } catch { /* private mode 等は無視 */ }
    setStep(0)
    onClose()
  }, [onClose])

  const measure = useCallback(() => {
    const el = document.querySelector(STEPS[step].selector)
    if (!el) { setRect(null); return }
    const r = el.getBoundingClientRect()
    setRect({ top: r.top, left: r.left, width: r.width, height: r.height })
  }, [step])

  useEffect(() => {
    if (!open) return
    const el = document.querySelector(STEPS[step].selector)
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    // スクロール完了を待ってから測る（smooth は非同期）
    const t = window.setTimeout(measure, 350)
    measure()
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.clearTimeout(t)
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [open, step, measure])

  if (!open) return null
  const s = STEPS[step]
  const last = step === STEPS.length - 1
  // 説明カードは高亮框の下、画面下端に近ければ上に出す
  const cardBelow = !rect || rect.top + rect.height < window.innerHeight * 0.62
  const cardTop = rect
    ? (cardBelow ? rect.top + rect.height + 14 : Math.max(12, rect.top - 190))
    : window.innerHeight / 2 - 90

  return (
    <div className="tour-overlay" role="dialog" aria-modal="true" aria-label="使い方ガイド">
      {rect && (
        <div
          className="tour-highlight"
          style={{
            top: rect.top - 6,
            left: rect.left - 6,
            width: rect.width + 12,
            height: rect.height + 12,
          }}
        />
      )}
      <div className="tour-card" style={{ top: cardTop }}>
        <p className="tour-step-count">{step + 1} / {STEPS.length}</p>
        <h3>{s.title}</h3>
        <p>{s.body}</p>
        <div className="tour-actions">
          <button type="button" className="ghost" onClick={finish}>スキップ</button>
          {step > 0 && (
            <button type="button" className="ghost" onClick={() => setStep(step - 1)}>戻る</button>
          )}
          <button
            type="button"
            onClick={() => (last ? finish() : setStep(step + 1))}
          >
            {last ? '完了' : '次へ'}
          </button>
        </div>
      </div>
    </div>
  )
}
