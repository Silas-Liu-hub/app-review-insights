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

export async function getResult(runId: string): Promise<any | null> {
  const r = await fetch(`${BASE}/runs/${runId}/result`)
  if (r.status === 202) return null
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export function streamEvents(
  runId: string,
  onEvent: (ev: StageEvent) => void,
  onEnd: () => void,
): EventSource {
  const es = new EventSource(`${BASE}/runs/${runId}/events`)
  es.onmessage = (e) => {
    const ev = JSON.parse(e.data)
    onEvent(ev)
    if (ev.stage === '__end__') {
      es.close()
      onEnd()
    }
  }
  es.onerror = () => {
    es.close()
    onEnd()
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
