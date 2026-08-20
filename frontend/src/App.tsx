import { useState } from 'react'
import InputPage from './pages/InputPage'
import RunPage from './pages/RunPage'
import ResultPage from './pages/ResultPage'

export type Phase = 'input' | 'run' | 'result'

const RUN_ID_KEY = 'ari_run_id'

export default function App() {
  // 刷新后可通过 localStorage 中的 run_id 恢复到运行页（重新连 SSE 拿结果）
  const [phase, setPhase] = useState<Phase>(() =>
    localStorage.getItem(RUN_ID_KEY) ? 'run' : 'input',
  )
  const [runId, setRunId] = useState(() => localStorage.getItem(RUN_ID_KEY) || '')
  const [result, setResult] = useState<any>(null)

  const startRun = (id: string) => {
    localStorage.setItem(RUN_ID_KEY, id)
    setRunId(id)
    setResult(null)
    setPhase('run')
  }
  const finishRun = (res: any) => {
    setResult(res)
    setPhase('result')
  }
  const backToInput = () => {
    localStorage.removeItem(RUN_ID_KEY)
    setRunId('')
    setResult(null)
    setPhase('input')
  }

  if (phase === 'run') {
    return <RunPage runId={runId} onDone={finishRun} onBack={backToInput} />
  }
  if (phase === 'result') {
    return <ResultPage result={result} onBack={backToInput} />
  }
  return <InputPage onStart={startRun} />
}
