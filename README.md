# App Review Insights

把 **App Store 用户评论**自动转化为**带证据的产品需求（PRD）与测试计划**。

输入一个美区 App Store 链接（或导入 JSON/CSV 评论数据），系统自动执行 10 步流水线，输出：

- 评论清洗统计（评分分布、去重、脱敏）
- LLM 动态归纳的评论主题与逐条分类
- 带证据的 Findings（问题清单：样本数 / 置信度 / 优先级 / 矛盾证据）
- PRD 需求 + 版本规划 + 测试用例
- 可追溯矩阵（评论 → finding → 需求 → 用例）

> 核心语义任务由 LLM 驱动（不硬编码关键词），统计与模型结论严格区分，每个结论都能追溯到真实评论。

## 架构

```
┌────────────┐   HTTP    ┌──────────────────────────────┐
│  React 前端 │ ────────▶ │  FastAPI 后端                │
│  (Vite+TS) │  SSE 进度  │  10 步流水线编排             │
└────────────┘ ◀──────── │  采集→清洗→分类→评估→规划→追溯 │
                         └───────────┬──────────────────┘
                                     │ OpenAI 兼容接口
                                     ▼
                          ┌─────────────────────┐
                          │ LLM（DeepSeek/Qwen/ │
                          │  GLM/OpenAI 任选）  │
                          └─────────────────────┘
```

- **后端**：Python 3.11+ / FastAPI / uvicorn / httpx / pandas / pydantic
- **前端**：React 18 / Vite / TypeScript / ECharts
- **LLM**：OpenAI 兼容接口，`base_url` / `api_key` / `model` 走环境变量，可切换任意提供商

## 快速开始

### 1. 准备环境

- Python 3.11+
- Node.js 18+（仅前端构建需要）

### 2. 配置模型（可选但推荐）

```bash
# 复制 .env.example 为 .env，填入真实值
cp .env.example .env
```

不配置模型也能运行：系统会**降级为确定性统计模式**并明确标注，绝不编造。

### 3. 一键启动

**Windows（PowerShell）：**

```powershell
.\scripts\start.ps1
```

**macOS / Linux：**

```bash
bash scripts/start.sh
```

脚本会：创建 Python 虚拟环境 → 安装依赖 → 构建前端 → 启动后端（托管前端）。完成后访问 <http://127.0.0.1:8000>。

### 4. 使用

1. 在首页输入美区 App Store 链接（如 `https://apps.apple.com/us/app/xxx/id839285684`）与目标
2. 点击「开始分析」，实时观看 10 步进度与中间产物
3. 在结果页查看 Findings / PRD / 测试用例 / 追溯矩阵，并导出 Markdown / JSON / CSV

也可「导入 JSON/CSV」离线分析本地评论数据。

### 5. 演示模式（离线）

首页勾选「**演示模式**」后点「开始演示」：跳过采集与 LLM，直接回放预置缓存结果
（`sample_data/demo_result.json`），完整展示 10 步进度、Findings、PRD、测试用例与追溯矩阵，
**无需网络与 API Key**。缓存只是演示便利，实时采集与 LLM 处理路径完整保留。

## 数据来源

评论通过 **Apple 官方 iTunes RSS 接口**采集，无需 API key：

```
https://itunes.apple.com/us/rss/customerreviews/page={1..10}/id={appId}/sortby={sortby}/json
```

- 每种排序（mostrecent / mosthelpful）最多约 500 条，两种排序合并约 1000 条（UI 与文档均如实标注此局限）
- 原始响应缓存于 `backend/data/cache/{app_id}/`，附 `meta.json` 标注来源与采集时间
- 缓存仅作演示便利，实时采集路径完整保留

详见 [docs/data-source.md](docs/data-source.md)。

## 模型配置

| 环境变量 | 说明 |
|---|---|
| `LLM_BASE_URL` | OpenAI 兼容接口地址 |
| `LLM_API_KEY` | API 密钥 |
| `LLM_MODEL` | 模型名 |
| `LLM_TEMPERATURE` | 采样温度（默认 0.2） |
| `LLM_TIMEOUT` | 超时秒数（默认 120） |

## 目录结构

```
├── backend/            # FastAPI 后端
│   ├── app/
│   │   ├── main.py     # 入口 + API + SSE
│   │   ├── config.py   # 配置
│   │   ├── schemas.py  # 数据模型
│   │   ├── pipeline.py # 10 步流水线编排
│   │   ├── collectors/ # 采集（URL/RSS/元数据/导入）
│   │   ├── cleaners/   # 清洗（规范化/去重/脱敏）
│   │   ├── analyzers/  # 分析（统计/主题/分类/findings）
│   │   ├── planner/    # 规划（PRD/版本/用例）
│   │   ├── validator/  # 追溯校验
│   │   ├── llm/        # LLM 客户端/提示词/安全层
│   │   └── export/     # 导出
│   └── tests/          # pytest
├── frontend/           # React + Vite + TS
│   └── src/pages/      # 输入 / 运行 / 结果三页
├── docs/               # 设计 / 数据来源 / 提示词 / 演示
├── sample_data/        # 样例评论（标注来源/时间）
├── scripts/            # 一键启动脚本
├── .env.example
└── README.md
```

## 防幻觉设计

- **引用校验**：模型输出的 `review_id` / `finding_id` 必须存在于输入，否则剔除或重试
- **摘录校验**：模型输出的 `excerpt` 必须逐字来自评论原文
- **强制字段**：每个结论带样本数、置信度、优先级、来源类型（model/stats/mixed）
- **降级不编造**：模型不可用时降级为确定性统计并明确标注 `source_kind=stats`

## FAQ

**Q：国内访问不了美区 App Store？**
A：走导入模式（上传 JSON/CSV），或配置代理。系统不依赖运行时网络即可演示。

**Q：没有 LLM API Key 能跑吗？**
A：能。系统降级为统计模式，评分分布 / 统计型 findings / 需求 / 用例仍可产出，UI 明确标注。

**Q：评论量为什么有限？**
A：官方 RSS 接口每排序约 500 条限制，这是数据源本身的局限，已在 UI 与文档如实披露。

## License

MIT
