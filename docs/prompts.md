# 模型与提示词（prompts.md）

## 模型配置

走 OpenAI 兼容接口，任选 OpenAI / DeepSeek / Qwen / GLM：

| 环境变量 | 示例 |
|---|---|
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` |
| `LLM_API_KEY` | `sk-...` |
| `LLM_MODEL` | `deepseek-chat` |
| `LLM_TEMPERATURE` | `0.2` |
| `LLM_TIMEOUT` | `120` |

## 调用点与提示词要点

所有调用点集中在 `backend/app/llm/prompts.py`，统一要求返回 JSON object。

| 阶段 | 函数 | 要点 |
|---|---|---|
| 主题发现 | `theme_discovery_messages` | 「基于给定评论归纳主题，不要预设分类；覆盖大部分评论」 |
| 评论分类 | `classify_messages` | 「review_id 必须真实存在；excerpt 逐字摘自原文」 |
| findings 归并 | `findings_messages` | 「support/conflict 评论 id 必须存在；给出 goal_relevance」 |
| 需求生成 | `requirements_messages` | 「finding_ids/review_ids 必须存在；给验收标准」 |
| 测试用例 | `testcases_messages` | 「requirement_id 必须存在；含前置/步骤/预期」 |

## 失败处理

1. 解析失败 → 提取 ```json 代码块 → 再失败重试 1 次 → 返回 None
2. 引用校验失败 → 剔除无效条目（不整体重试）
3. 模型不可用/超时 → 该阶段降级为确定性逻辑，标注 `stats`

## 防幻觉措施

| 措施 | 实现位置 |
|---|---|
| review_id 引用校验 | `llm/safety.py::validate_review_refs` + 各 analyzer 内联校验 |
| excerpt 原文校验 | `llm/safety.py::is_excerpt_from_text` |
| JSON 修复 | `llm/client.py::_parse_json` |
| 强制字段 | pydantic 模型 + 各阶段默认值 |
| 降级不编造 | 模型失败时用统计结果，`source_kind=stats` |
