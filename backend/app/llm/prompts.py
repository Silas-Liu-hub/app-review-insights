"""提示词集中管理：所有 LLM 调用点在此定义，便于审查与调优。

约定：全部要求返回 JSON object；所有 review_id / finding_id 必须来自输入，
摘录必须逐字来自评论原文 —— 与 safety.py 的校验配合防幻觉。
"""
from __future__ import annotations

import json
from typing import Any

SYSTEM_ANALYST = (
    "你是一名资深产品分析师，负责把 App Store 用户评论转化为可执行的产品需求。"
    "你只依据给定的评论数据得出结论，绝不编造不存在的评论、编号或事实。"
    "所有输出必须是合法 JSON。"
)


def theme_discovery_messages(reviews: list[dict[str, Any]]) -> list[dict[str, str]]:
    """主题发现：基于分层抽样评论归纳 5~15 个主题。"""
    user = (
        "以下是某 App 的用户评论样本（已按评分分层抽样）。\n"
        "请归纳出 5~15 个主题，要求：\n"
        "1) 主题必须基于给定评论归纳，不要预设分类；\n"
        "2) 主题要能覆盖大部分评论，命名简洁；\n"
        "3) 每个主题给出 description、keywords 和 1~3 个 example_review_ids（必须来自输入）。\n\n"
        "评论数据：\n"
        + json.dumps(reviews, ensure_ascii=False)
        + "\n\n输出 JSON（仅输出 JSON，不要其他文字）：\n"
        '{"themes": [{"id": "T01", "name": "...", "description": "...", '
        '"keywords": ["..."], "example_review_ids": ["..."]}]}'
    )
    return [
        {"role": "system", "content": SYSTEM_ANALYST},
        {"role": "user", "content": user},
    ]


def classify_messages(
    reviews: list[dict[str, Any]], themes: list[dict[str, Any]]
) -> list[dict[str, str]]:
    """评论分类：把每条评论归到最相关主题（可多主题）。"""
    user = (
        "以下是评论列表和主题列表。请把每条评论归类到最相关的主题（可为空或多主题）。\n"
        "要求：\n"
        "1) review_id 必须是输入中的真实 id；\n"
        "2) excerpt 必须逐字摘自该评论的 body（原文片段）；\n"
        "3) confidence 为 0~1 的把握度。\n\n"
        "主题列表：\n"
        + json.dumps(themes, ensure_ascii=False)
        + "\n\n评论列表：\n"
        + json.dumps(reviews, ensure_ascii=False)
        + "\n\n输出 JSON（仅输出 JSON）：\n"
        '{"classifications": [{"review_id": "...", "theme_ids": ["T01"], '
        '"confidence": 0.9, "excerpt": "原文片段"}]}'
    )
    return [
        {"role": "system", "content": SYSTEM_ANALYST},
        {"role": "user", "content": user},
    ]


def findings_messages(
    theme: dict[str, Any], reviews: list[dict[str, Any]], goal: str
) -> list[dict[str, str]]:
    """findings 归并：总结某主题下的用户问题。"""
    user = (
        f"分析目标：{goal}\n\n"
        f"主题：{theme.get('name')}（{theme.get('description')}）\n"
        "以下是该主题下的评论（含评分与日期）。请总结该主题下的用户问题，形成 findings。\n"
        "要求：\n"
        "1) support_review_ids 与 conflict_review_ids 必须是输入中的真实 id；\n"
        "2) 若存在与主结论矛盾的评论，放入 conflict_review_ids 并说明；\n"
        "3) confidence 取 high/medium/low；\n"
        "4) goal_relevance 为 0~1，表示与分析目标的相关度。\n\n"
        "评论数据：\n"
        + json.dumps(reviews, ensure_ascii=False)
        + "\n\n输出 JSON（仅输出 JSON）：\n"
        '{"findings": [{"title": "...", "summary": "...", '
        '"support_review_ids": ["..."], "conflict_review_ids": ["..."], '
        '"confidence": "medium", "goal_relevance": 0.7}]}'
    )
    return [
        {"role": "system", "content": SYSTEM_ANALYST},
        {"role": "user", "content": user},
    ]


def requirements_messages(
    findings: list[dict[str, Any]], goal: str
) -> list[dict[str, str]]:
    """需求生成：从 findings（含证据）产出 PRD 需求。"""
    user = (
        f"分析目标：{goal}\n\n"
        "以下是已归并的用户问题 findings（含证据）。请生成 PRD 需求。\n"
        "要求：\n"
        "1) finding_ids 与 review_ids 必须是输入中的真实 id；\n"
        "2) 每条需求给出验收标准 acceptance_criteria；\n"
        "3) priority 取 P0/P1/P2。\n\n"
        "findings：\n"
        + json.dumps(findings, ensure_ascii=False)
        + "\n\n输出 JSON（仅输出 JSON）：\n"
        '{"requirements": [{"title": "...", "description": "...", '
        '"priority": "P1", "acceptance_criteria": ["..."], '
        '"finding_ids": ["F01"], "review_ids": ["..."]}]}'
    )
    return [
        {"role": "system", "content": SYSTEM_ANALYST},
        {"role": "user", "content": user},
    ]


def translate_messages(reviews: list[dict[str, Any]]) -> list[dict[str, str]]:
    """把非英文评论翻译成英文（保留原意）。"""
    user = (
        "请把以下用户评论翻译成英文，保留原意，输出翻译后的正文。\n"
        "要求：review_id 必须与输入一致；只输出 JSON。\n\n"
        "评论列表：\n"
        + json.dumps(reviews, ensure_ascii=False)
        + '\n\n输出 JSON：\n{"translations": [{"review_id": "...", "translated_body": "..."}]}'
    )
    return [
        {"role": "system", "content": "You are a professional translator. Output JSON only."},
        {"role": "user", "content": user},
    ]


def testcases_messages(
    requirements: list[dict[str, Any]]
) -> list[dict[str, str]]:
    """测试用例生成：每个需求生成 2~5 个用例。"""
    user = (
        "以下是 PRD 需求列表。请为每个需求生成 2~5 个测试用例。\n"
        "要求：\n"
        "1) requirement_id 与 review_ids 必须是输入中的真实 id；\n"
        "2) 用例包含 preconditions、steps、expected_result。\n\n"
        "需求列表：\n"
        + json.dumps(requirements, ensure_ascii=False)
        + "\n\n输出 JSON（仅输出 JSON）：\n"
        '{"test_cases": [{"requirement_id": "REQ-001", "title": "...", '
        '"preconditions": ["..."], "steps": ["..."], "expected_result": "...", '
        '"review_ids": ["..."]}]}'
    )
    return [
        {"role": "system", "content": SYSTEM_ANALYST},
        {"role": "user", "content": user},
    ]
