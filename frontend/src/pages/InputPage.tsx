import { useEffect, useState } from 'react'
import { startAnalyze, importFile, startDemo, health } from '../api/client'

const GOALS = [
  '订阅转化与可用性',
  '关注低分评论',
  '特定版本问题',
  '崩溃与稳定性',
  '综合体验分析',
]

export default function InputPage({ onStart }: { onStart: (id: string) => void }) {
  const [url, setUrl] = useState('')
  const [goal, setGoal] = useState(GOALS[0])
  const [customGoal, setCustomGoal] = useState('')
  const [demoMode, setDemoMode] = useState(false)
  const [maxReviews, setMaxReviews] = useState('')
  const [translate, setTranslate] = useState(false)
  const [modelInfo, setModelInfo] = useState<any>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [file, setFile] = useState<File | null>(null)

  useEffect(() => {
    health()
      .then(setModelInfo)
      .catch(() => {})
  }, [])

  const goalText = goal === '自定义' ? customGoal : goal

  const buildOptions = () => {
    const options: Record<string, any> = {}
    if (maxReviews.trim()) {
      options.max_reviews = parseInt(maxReviews, 10) || 0
    }
    options.translate = translate
    return options
  }

  const handleStart = async () => {
    setError('')
    setBusy(true)
    try {
      let res
      if (demoMode) {
        res = await startDemo()
      } else {
        res = await startAnalyze(url, goalText || '综合体验分析', buildOptions())
      }
      onStart(res.run_id)
    } catch (e: any) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const handleImport = async () => {
    if (!file) {
      setError('请先选择 JSON/CSV 文件')
      return
    }
    setError('')
    setBusy(true)
    try {
      const res = await importFile(file, goalText || '综合体验分析')
      onStart(res.run_id)
    } catch (e: any) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const modelLabel = !modelInfo
    ? '加载中…'
    : modelInfo.llm_available
      ? modelInfo.model
      : '未配置（统计模式）'

  return (
    <div className="app">
      <div className="topbar">
        <div>
          <h1>App Review Insights</h1>
          <div className="sub">
            把 App Store 评论自动转化为带证据的产品需求与测试计划
          </div>
        </div>
        <span className="badge">LLM 驱动 · 证据可追溯</span>
      </div>

      <div className="panel">
        <h2>输入分析目标</h2>
        <label className="check-row" style={{ marginBottom: 10 }}>
          <input
            type="checkbox"
            checked={demoMode}
            onChange={(e) => setDemoMode(e.target.checked)}
          />
          演示模式（跳过采集与 LLM，回放预置缓存结果，离线可用）
        </label>

        {!demoMode && (
          <>
            <label>App Store 链接（美区，含 /id 数字）</label>
            <input
              type="text"
              placeholder="https://apps.apple.com/us/app/xxx/id839285684"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
            <div style={{ height: 12 }} />
          </>
        )}

        <div className="row">
          <div>
            <label>分析目标</label>
            <select value={goal} onChange={(e) => setGoal(e.target.value)}>
              {GOALS.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
              <option value="自定义">自定义…</option>
            </select>
          </div>
          {goal === '自定义' && (
            <div>
              <label>自定义目标</label>
              <input
                type="text"
                value={customGoal}
                onChange={(e) => setCustomGoal(e.target.value)}
                placeholder="描述你想分析的具体目标"
              />
            </div>
          )}
        </div>

        <div style={{ height: 14 }} />
        <details>
          <summary style={{ cursor: 'pointer', fontSize: 13, color: 'var(--muted)' }}>
            高级选项
          </summary>
          <div style={{ height: 10 }} />
          <div className="row">
            <div>
              <label>评论上限（留空 = 全部）</label>
              <input
                type="text"
                inputMode="numeric"
                placeholder="例如 200"
                value={maxReviews}
                onChange={(e) => setMaxReviews(e.target.value)}
              />
            </div>
            <div>
              <label>翻译非英文评论（LLM）</label>
              <label className="check-row" style={{ marginTop: 8 }}>
                <input
                  type="checkbox"
                  checked={translate}
                  onChange={(e) => setTranslate(e.target.checked)}
                />
                开启翻译（原文保留在本地）
              </label>
            </div>
            <div>
              <label>当前模型（.env 配置）</label>
              <div className="mono" style={{ padding: '10px 0' }}>
                {modelLabel}
              </div>
            </div>
          </div>
        </details>

        <div style={{ height: 16 }} />
        <button
          className="primary-lg"
          onClick={handleStart}
          disabled={busy || (!demoMode && !url.trim())}
        >
          {demoMode ? '开始演示' : '开始分析'}
        </button>
      </div>

      <div className="panel">
        <h2>或导入数据</h2>
        <label>上传 JSON / CSV 评论文件（字段兼容 id/rating/title/body/date/version/author）</label>
        <input
          type="file"
          accept=".json,.csv"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
        <div style={{ height: 12 }} />
        <button className="secondary" onClick={handleImport} disabled={busy || !file}>
          导入并分析
        </button>
      </div>

      {error && (
        <div className="panel" style={{ borderColor: 'var(--err)' }}>
          <div style={{ color: 'var(--err)' }}>⚠️ {error}</div>
        </div>
      )}
    </div>
  )
}
