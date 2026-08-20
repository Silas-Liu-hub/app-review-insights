const BASE = '/api'

export interface StageEvent {
  run_id: string
  stage: string
  status: string
  message: string
  artifacts: Record<string, any>
  ts: string
}

export async function health(): Promise<any> {
  const r = await fetch(`${BASE}/health`)
  return r.json()
}

export async function startAnalyze(
  appUrl: string,
  goal: string,
  options?: Record<string, any>,
): Promise<{ run_id: string }> {
  const r = await fetch(`${BASE}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ app_url: appUrl, goal, options: options || {} }),
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export async function startDemo(): Promise<{ run_id: string }> {
  const r = await fetch(`${BASE}/demo`, { method: 'POST' })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export async function importFile(
  file: File,
  goal: string,
): Promise<{ run_id: string; imported: number; errors: string[] }> {
  const fd = new FormData()
  fd.append('file', file)
  fd.append('goal', goal)
  const r = await fetch(`${BASE}/import`, { method: 'POST', body: fd })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export interface ResultResponse {
  ok: boolean
  result?: any
  error?: string
}

export async function getResult(runId: string): Promise<ResultResponse> {
  try {
    const r = await fetch(`${BASE}/runs/${runId}/result`)
    if (r.status === 202) return { ok: false, error: 'running' }
    if (!r.ok) return { ok: false, error: await r.text() }
    return { ok: true, result: await r.json() }
  } catch (e: any) {
    return { ok: false, error: String(e) }
  }
}

export function streamEvents(
  runId: string,
  onEvent: (ev: StageEvent) => void,
  onEnd: () => void,
): EventSource {
  const es = new EventSource(`${BASE}/runs/${runId}/events`)
  let ended = false
  let receivedAny = false
  let errorCount = 0
  es.onmessage = (e) => {
    receivedAny = true
    errorCount = 0
    let ev: StageEvent
    try {
      ev = JSON.parse(e.data)
    } catch {
      return
    }
    onEvent(ev)
    if (ev.stage === '__end__') {
      ended = true
      es.close()
      onEnd()
    }
  }
  es.onerror = () => {
    // 仅在已正常结束（收到 __end__）时关闭；否则是断连，交给 EventSource 自动重连
    if (ended) {
      es.close()
      return
    }
    errorCount++
    // 连续失败且从未收到任何事件：run 可能不存在（如后端已重启），停止重连
    if (errorCount >= 5 && !receivedAny) {
      es.close()
      onEnd()
    }
  }
  return es
}

export async function exportResult(
  runId: string,
  format: string,
): Promise<any> {
  const r = await fetch(`${BASE}/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_id: runId, format }),
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}
