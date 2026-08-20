import { useEffect, useRef, useState } from 'react'
import { streamEvents, getResult, StageEvent } from '../api/client'

const STAGES = [
  { key: 'scope', label: '确定范围' },
  { key: 'collect', label: '采集评论' },
  { key: 'clean', label: '清洗数据' },
  { key: 'classify', label: '动态分类' },
  { key: 'findings', label: '证据评估' },
  { key: 'plan', label: '版本规划 / PRD' },
  { key: 'testcases', label: '测试用例' },
  { key: 'trace', label: '追溯校验' },
  { key: 'export', label: '导出交付' },
]

function fmtTime(t?: { start: number; end?: number }) {
  if (!t) return ''
  const ms = (t.end ?? Date.now()) - t.start
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`
}

export default function RunPage({
  runId,
  onDone,
  onBack,
}: {
  runId: string
  onDone: (res: any) => void
  onBack: () => void
}) {
  const [statusMap, setStatusMap] = useState<Record<string, string>>({})
  const [logs, setLogs] = useState<string[]>([])
  const [artifacts, setArtifacts] = useState<Record<string, any>>({})
  const [stageTimes, setStageTimes] = useState<
    Record<string, { start: number; end?: number }>
  >({})
  const [error, setError] = useState('')
  const doneRef = useRef(false)

  useEffect(() => {
    const es = streamEvents(
      runId,
      (ev: StageEvent) => {
        setStatusMap((m) => ({ ...m, [ev.stage]: ev.status }))
        setLogs((l) => [...l, `[${ev.stage}] ${ev.message}`])
        const now = Date.now()
        if (ev.status === 'running') {
          setStageTimes((t) => ({ ...t, [ev.stage]: { start: now } }))
        } else if (ev.status === 'done' || ev.status === 'error') {
          setStageTimes((t) => {
            const prev = t[ev.stage]
            if (prev && prev.end === undefined) {
              return { ...t, [ev.stage]: { ...prev, end: now } }
            }
            return t
          })
        }
        if (ev.artifacts && Object.keys(ev.artifacts).length) {
          setArtifacts((a) => ({ ...a, [ev.stage]: ev.artifacts }))
        }
        if (ev.status === 'error' && ev.message) {
          setError(ev.message)
        }
      },
      async () => {
        if (doneRef.current) return
        doneRef.current = true
        const res = await getResult(runId)
        if (res.ok && res.result) {
          onDone(res.result)
        } else if (res.error && res.error !== 'running') {
          setError(res.error)
        }
      },
    )
    return () => es.close()
  }, [runId])

  return (
    <div className="app">
      <div className="topbar">
        <h1>分析进行中</h1>
        <button className="secondary" onClick={onBack}>
          返回
        </button>
      </div>

      {error && (
        <div className="panel" style={{ borderColor: 'var(--err)' }}>
          <div style={{ color: 'var(--err)', fontWeight: 600, marginBottom: 6 }}>
            ⚠️ 分析失败
          </div>
          <div className="evidence" style={{ wordBreak: 'break-all' }}>
            {error}
          </div>
          <div style={{ marginTop: 12 }}>
            <button onClick={onBack}>返回重新尝试</button>
          </div>
        </div>
      )}

      <div className="grid grid-2">
        <div className="panel">
          <h2>流水线进度</h2>
          <div className="stage-list">
            {STAGES.map((s) => {
              const st = statusMap[s.key]
              return (
                <div
                  key={s.key}
                  className={`stage-item ${st === 'running' ? 'active' : ''}`}
                >
                  <span className={`dot ${st || ''}`} />
                  <span style={{ flex: 1 }}>{s.label}</span>
                  <span className="mono" style={{ width: 90, textAlign: 'right' }}>
                    {st === 'running' ? fmtTime(stageTimes[s.key]) : ''}
                  </span>
                  <span className="mono">{st || '—'}</span>
                </div>
              )
            })}
          </div>
        </div>

        <div className="panel">
          <h2>实时日志</h2>
          <div className="logs">
            {logs.map((l, i) => (
              <div key={i} className="line">
                {l}
              </div>
            ))}
            {logs.length === 0 && <div className="empty">等待开始…</div>}
          </div>
        </div>
      </div>

      {Object.keys(artifacts).length > 0 && (
        <div className="panel">
          <h2>中间产物（可展开）</h2>
          <pre className="logs">{JSON.stringify(artifacts, null, 2)}</pre>
        </div>
      )}
    </div>
  )
}
