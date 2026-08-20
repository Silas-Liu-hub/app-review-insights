"""导出：Markdown PRD 文档、JSON 完整结果、CSV 数据表。"""
from __future__ import annotations

import csv
import io
import json

from ..schemas import PipelineResult


def export_json(result: PipelineResult) -> str:
    """完整结果 JSON（可复现）。"""
    return json.dumps(result.model_dump(), ensure_ascii=False, indent=2)


def export_markdown(result: PipelineResult) -> str:
    """带证据链的 PRD Markdown 文档，可直接交付。"""
    app = result.app
    lines: list[str] = []
    lines.append(f"# {app.name or app.app_id} — 评论洞察分析报告")
    lines.append("")
    lines.append(f"- 应用 ID：`{app.app_id}`")
    lines.append(
        f"- 应用评分：{app.rating if app.rating is not None else '-'}"
        f"（{app.rating_count if app.rating_count is not None else '-'} 条评价）"
    )
    lines.append(f"- 分析评论数：{len(result.reviews)}")
    lines.append("")

    s = result.stats
    lines.append("## 数据概览")
    lines.append(f"- 平均分：{s.get('avg_rating', '-')}")
    lines.append(f"- 评分分布：{s.get('rating_distribution', {})}")
    lines.append(f"- 近 30 天评论：{s.get('recent_30d_count', 0)}")
    lines.append("")

    lines.append("## 问题清单（Findings）")
    for f in result.findings:
        lines.append(f"### {f.id} {f.title}")
        lines.append(
            f"- 优先级 {f.priority}｜置信度 {f.confidence}｜样本数 {f.sample_count}"
            f"｜来源 {f.source_kind}"
        )
        lines.append(f"- 摘要：{f.summary}")
        shown = f.review_ids[:5]
        suffix = " …" if len(f.review_ids) > 5 else ""
        lines.append(f"- 支撑评论：{', '.join(shown)}{suffix}")
        if f.conflicts:
            lines.append(f"- 矛盾证据：{'；'.join(f.conflicts)}")
        if f.assumption:
            lines.append("- ⚠️ 证据不足，标记为假设")
        lines.append("")

    lines.append("## 需求（PRD）")
    for r in result.requirements:
        lines.append(f"### {r.id} {r.title}（{r.priority}）")
        lines.append(f"- 描述：{r.description}")
        if r.acceptance_criteria:
            lines.append("- 验收标准：")
            for a in r.acceptance_criteria:
                lines.append(f"  - {a}")
        lines.append("")

    lines.append("## 版本规划")
    for v in result.version_plan:
        lines.append(
            f"- **{v.version} {v.name}**：{v.goal}（{len(v.requirement_ids)} 条需求）"
        )
    lines.append("")

    lines.append("## 测试用例")
    for tc in result.test_cases:
        lines.append(f"### {tc.id} {tc.title}")
        lines.append(f"- 关联需求：{tc.requirement_id}")
        if tc.preconditions:
            lines.append(f"- 前置条件：{'；'.join(tc.preconditions)}")
        lines.append(f"- 步骤：{' → '.join(tc.steps)}")
        lines.append(f"- 预期结果：{tc.expected_result}")
        lines.append("")

    lines.append("## 追溯与局限")
    lines.append(f"- 孤儿 finding：{result.trace.orphaned_findings or '无'}")
    lines.append(f"- 无支撑需求：{result.trace.unsupported_requirements or '无'}")
    lines.append(f"- 缺失用例需求：{result.trace.missing_testcases or '无'}")
    lines.append(f"- 假设清单：{result.trace.assumptions or '无'}")
    lines.append("")
    lines.append(f"- 数据来源：{result.meta.get('data_source', '-')}")
    lines.append(f"- 模型：{result.meta.get('model', '未启用（统计模式）')}")
    return "\n".join(lines)


def export_csv(result: PipelineResult) -> dict[str, str]:
    """返回 {文件名: CSV 文本}：评论 / findings / 需求 / 用例。"""
    outputs: dict[str, str] = {}

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        ["id", "rating", "title", "body", "author", "date", "version", "source", "is_duplicate"]
    )
    for r in result.reviews:
        w.writerow([r.id, r.rating, r.title, r.body, r.author, r.date, r.version, r.source, r.is_duplicate])
    outputs["reviews.csv"] = buf.getvalue()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "theme_id", "title", "summary", "sample_count", "severity", "recency", "priority", "confidence", "source_kind", "assumption"])
    for f in result.findings:
        w.writerow([f.id, f.theme_id, f.title, f.summary, f.sample_count, f.severity_score, f.recency_score, f.priority, f.confidence, f.source_kind, f.assumption])
    outputs["findings.csv"] = buf.getvalue()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "title", "priority", "description", "finding_ids", "review_ids", "target_version"])
    for r in result.requirements:
        w.writerow([r.id, r.title, r.priority, r.description, "|".join(r.finding_ids), "|".join(r.review_ids), r.target_version])
    outputs["requirements.csv"] = buf.getvalue()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "requirement_id", "title", "preconditions", "steps", "expected_result"])
    for tc in result.test_cases:
        w.writerow([tc.id, tc.requirement_id, tc.title, "|".join(tc.preconditions), "|".join(tc.steps), tc.expected_result])
    outputs["test_cases.csv"] = buf.getvalue()

    return outputs
