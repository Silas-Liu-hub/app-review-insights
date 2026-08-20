import { useEffect, useMemo, useRef } from 'react'
import * as echarts from 'echarts'
import { exportResult } from '../api/client'

function download(filename: string, content: string, type: string) {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

function Chart({ option }: { option: any }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!ref.current) return
    const chart = echarts.init(ref.current)
    chart.setOption(option)
    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [option])
  return <div ref={ref} className="chart" />
}

export default function ResultPage({
  result,
  onBack,
}: {
  result: any
  onBack: () => void
}) {
  if (!result) {
    return (
      <div className="app">
        <div className="empty">结果尚未就绪。</div>
      </div>
    )
  }

  // 图表配置用 useMemo 稳定引用，避免每次渲染重建 ECharts 实例
  const { ratingOpt, themeOpt, graphOpt } = useMemo(() => {
    const s = result.stats || {}
    const ratingOpt = {
      backgroundColor: 'transparent',
      tooltip: {},
      xAxis: { type: 'category', data: ['1 星', '2 星', '3 星', '4 星', '5 星'] },
      yAxis: { type: 'value' },
      series: [
        {
          type: 'bar',
          data: [1, 2, 3, 4, 5].map(
            (i) => (s.rating_distribution || {})[String(i)] || 0,
          ),
          itemStyle: { color: '#38bdf8' },
        },
      ],
    }

    const themeCounts: Record<string, number> = {}
    ;(result.review_themes || []).forEach((rt: any) => {
      ;(rt.theme_ids || []).forEach((tid: string) => {
        themeCounts[tid] = (themeCounts[tid] || 0) + 1
      })
    })
    const themeNames: Record<string, string> = {}
    ;(result.themes || []).forEach((t: any) => {
      themeNames[t.id] = t.name
    })
    const themeOpt = {
      backgroundColor: 'transparent',
      tooltip: { trigger: 'item' },
      series: [
        {
          type: 'pie',
          radius: ['40%', '70%'],
          data: Object.entries(themeCounts).map(([id, v]) => ({
            name: themeNames[id] || id,
            value: v,
          })),
          label: { color: '#94a3b8', fontSize: 11 },
        },
      ],
    }

    // 追溯关系图：finding -> requirement -> test_case
    const graphNodes: any[] = []
    const graphLinks: any[] = []
    ;(result.findings || []).forEach((f: any) => {
      graphNodes.push({ id: f.id, name: f.id, category: 0, symbolSize: 30 })
    })
    ;(result.requirements || []).forEach((r: any) => {
      graphNodes.push({ id: r.id, name: r.id, category: 1, symbolSize: 38 })
      ;(r.finding_ids || []).forEach((fid: string) => {
        graphLinks.push({ source: fid, target: r.id })
      })
    })
    ;(result.test_cases || []).forEach((tc: any) => {
      graphNodes.push({ id: tc.id, name: tc.id, category: 2, symbolSize: 22 })
      graphLinks.push({ source: tc.requirement_id, target: tc.id })
    })
    const graphOpt = {
      backgroundColor: 'transparent',
      tooltip: {},
      legend: [{ data: ['Finding', '需求', '用例'], textStyle: { color: '#94a3b8' } }],
      series: [
        {
          type: 'graph',
          layout: 'force',
          roam: true,
          draggable: true,
          data: graphNodes,
          links: graphLinks,
          categories: [
            { name: 'Finding', itemStyle: { color: '#38bdf8' } },
            { name: '需求', itemStyle: { color: '#fbbf24' } },
            { name: '用例', itemStyle: { color: '#34d399' } },
          ],
          label: { show: true, fontSize: 10, color: '#94a3b8' },
          force: { repulsion: 150, edgeLength: 70 },
        },
      ],
    }
    return { ratingOpt, themeOpt, graphOpt }
  }, [result])

  const handleExport = async (format: string) => {
    try {
      const res = await exportResult(result.meta.run_id, format)
      if (format === 'json') {
        download('result.json', res.content, 'application/json')
      } else if (format === 'csv') {
        Object.entries(res.files || {}).forEach(([name, content]) =>
          download(name, '\uFEFF' + content, 'text/csv'), // BOM 防 Excel 中文乱码
        )
      } else {
        download('prd.md', res.content, 'text/markdown')
      }
    } catch (e: any) {
      alert(String(e))
    }
  }

  return (
    <div className="app">
      <div className="topbar">
        <div>
          <h1>{result.app?.name || result.app?.app_id} — 分析报告</h1>
          <div className="sub">
            分析目标：{result.meta?.goal || '-'} ｜ 数据来源：{result.meta?.data_source || '-'}
            　{result.meta?.model_available ? `模型：${result.meta.model}` : '模型：未启用（统计模式）'}
          </div>
        </div>
        <button className="secondary" onClick={onBack}>
          ← 返回
        </button>
      </div>

      <div className="toolbar">
        <button onClick={() => handleExport('markdown')}>导出 Markdown PRD</button>
        <button className="secondary" onClick={() => handleExport('json')}>
          导出 JSON
        </button>
        <button className="secondary" onClick={() => handleExport('csv')}>
          导出 CSV
        </button>
      </div>

      <div className="grid grid-3">
        <div className="card">
          <div className="metric">{result.reviews?.length || 0}</div>
          <div className="metric-label">有效评论数</div>
        </div>
        <div className="card">
          <div className="metric">{s.avg_rating ?? '-'}</div>
          <div className="metric-label">平均评分</div>
        </div>
        <div className="card">
          <div className="metric">{result.findings?.length || 0}</div>
          <div className="metric-label">Findings 数</div>
        </div>
        <div className="card">
          <div className="metric">{result.themes?.length || 0}</div>
          <div className="metric-label">主题数</div>
        </div>
        <div className="card">
          <div className="metric">{result.requirements?.length || 0}</div>
          <div className="metric-label">需求数</div>
        </div>
        <div className="card">
          <div className="metric">{result.test_cases?.length || 0}</div>
          <div className="metric-label">测试用例数</div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="panel">
          <h2>评分分布</h2>
          <Chart option={ratingOpt} />
        </div>
        <div className="panel">
          <h2>主题分布</h2>
          <Chart option={themeOpt} />
        </div>
      </div>

      <div className="panel">
        <h2>问题清单（Findings）</h2>
        {(result.findings || []).map((f: any) => (
          <div key={f.id} className="card" style={{ marginBottom: 12 }}>
            <div className="title">
              {f.id} {f.title}{' '}
              <span className={`tag ${f.priority}`}>{f.priority}</span>
              <span className={`tag ${f.confidence}`}>置信 {f.confidence}</span>
              <span className={`tag ${f.source_kind}`}>{f.source_kind}</span>
              {f.assumption && <span className="tag low">假设</span>}
            </div>
            <div className="evidence">{f.summary}</div>
            <div className="evidence">
              <span className="mono">
                样本 {f.sample_count} ｜ 严重度 {f.severity_score} ｜ 近期 {f.recency_score}
              </span>
            </div>
            {(f.conflicts || []).length > 0 && (
              <div className="evidence" style={{ color: 'var(--warn)' }}>
                矛盾证据：{f.conflicts.join('；')}
              </div>
            )}
            <div className="mono">支撑评论：{(f.review_ids || []).slice(0, 6).join(', ')}
              {(f.review_ids || []).length > 6 ? ' …' : ''}
            </div>
          </div>
        ))}
        {(!result.findings || result.findings.length === 0) && (
          <div className="empty">暂无 findings</div>
        )}
      </div>

      <div className="panel">
        <h2>需求（PRD）与版本规划</h2>
        <div className="timeline">
          {(result.version_plan || []).map((v: any, i: number) => (
            <div key={v.version} className="timeline-wrap">
              <div className="card" style={{ flex: 1 }}>
                <div className="title">
                  {v.version} {v.name}
                </div>
                <div className="evidence">{v.goal}</div>
                <div className="mono">{v.requirement_ids?.length || 0} 条需求</div>
              </div>
              {i < (result.version_plan || []).length - 1 && (
                <div className="timeline-arrow">→</div>
              )}
            </div>
          ))}
        </div>
        <div style={{ height: 12 }} />
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>标题</th>
              <th>优先级</th>
              <th>验收标准</th>
              <th>证据</th>
            </tr>
          </thead>
          <tbody>
            {(result.requirements || []).map((r: any) => (
              <tr key={r.id}>
                <td className="mono">{r.id}</td>
                <td>{r.title}</td>
                <td>
                  <span className={`tag ${r.priority}`}>{r.priority}</span>
                </td>
                <td>{(r.acceptance_criteria || []).join('；')}</td>
                <td className="mono">{(r.review_ids || []).length} 条评论</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <h2>测试用例</h2>
        <div className="grid grid-2">
          {(result.test_cases || []).map((tc: any) => (
            <div key={tc.id} className="card">
              <div className="title">
                {tc.id} {tc.title}{' '}
                <span className="mono">→ {tc.requirement_id}</span>
              </div>
              {tc.preconditions?.length > 0 && (
                <div className="evidence">前置：{tc.preconditions.join('；')}</div>
              )}
              <div className="evidence">步骤：{tc.steps?.join(' → ')}</div>
              <div className="evidence">预期：{tc.expected_result}</div>
            </div>
          ))}
        </div>
        {(!result.test_cases || result.test_cases.length === 0) && (
          <div className="empty">暂无测试用例</div>
        )}
      </div>

      <div className="panel">
        <h2>追溯矩阵</h2>
        {graphNodes.length > 0 && (
          <div style={{ height: 400, marginBottom: 16 }}>
            <Chart option={graphOpt} />
          </div>
        )}
        <table>
          <thead>
            <tr>
              <th>需求</th>
              <th>标题</th>
              <th>支撑 Finding</th>
              <th>支撑评论</th>
              <th>测试用例</th>
              <th>覆盖</th>
            </tr>
          </thead>
          <tbody>
            {(result.trace?.matrix || []).map((row: any) => (
              <tr key={row.requirement_id}>
                <td className="mono">{row.requirement_id}</td>
                <td>{row.title}</td>
                <td className="mono">{row.finding_ids?.join(', ') || '—'}</td>
                <td className="mono">{row.review_ids?.length || 0}</td>
                <td className="mono">{row.test_case_ids?.join(', ') || '—'}</td>
                <td>{row.covered ? '✅' : '⚠️ 缺失'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ height: 12 }} />
        <div className="evidence">
          <div>孤儿 finding：{result.trace?.orphaned_findings?.join(', ') || '无'}</div>
          <div>无支撑需求：{result.trace?.unsupported_requirements?.join(', ') || '无'}</div>
          <div>假设清单：{result.trace?.assumptions?.join('；') || '无'}</div>
        </div>
      </div>
    </div>
  )
}
