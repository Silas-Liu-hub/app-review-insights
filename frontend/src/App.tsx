import { useState } from 'react'
import InputPage from './pages/InputPage'
import RunPage from './pages/RunPage'
import ResultPage from './pages/ResultPage'

export type Phase = 'input' | 'run' | 'result'

export default function App() {
  const [phase, setPhase] = useState<Phase>('input')
  const [runId, setRunId] = useState('')
  const [result, setResult] = useState<any>(null)

  const startRun = (id: string) => {
    setRunId(id)
    setPhase('run')
  }
  const finishRun = (res: any) => {
    setResult(res)
    setPhase('result')
  }

  if (phase === 'run') {
    return (
      <RunPage
        runId={runId}
        onDone={finishRun}
        onBack={() => setPhase('input')}
      />
    )
  }
  if (phase === 'result') {
    return <ResultPage result={result} onBack={() => setPhase('input')} />
  }
  return <InputPage onStart={startRun} />
}
