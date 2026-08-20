"""findings 归并：LLM 总结 + 规则打分（严重度/近期/样本数/优先级）。"""
from __future__ import annotations

import datetime
from typing import Any

from ..llm.client import LLMClient
from ..llm.prompts import findings_messages
from ..llm.safety import normalize_id_list, safe_float
from ..schemas import CleanedReview, Finding, ReviewTheme, Theme, review_text_for_llm

CRITICAL_KEYWORDS = (
    "crash", "崩溃", "闪退", "无法打开", "打不开", "黑屏",
    "payment", "付费", "订阅", "subscription", "扣费", "无法购买", "退款",
)


def _parse_dt(date_str: str) -> datetime.datetime | None:
    try:
        dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    # 无时区信息按 UTC 处理，避免 naive/aware 相减崩溃
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt


def _is_recent(date_str: str, days: int = 30) -> bool:
    dt = _parse_dt(date_str)
    if dt is None:
        return False
    now = datetime.datetime.now(datetime.timezone.utc)
    return (now - dt).days <= days


def _compute_scores(
    review_ids: list[str], review_map: dict[str, CleanedReview]
) -> tuple[float, float]:
    """返回 (severity_score 低分占比, recency_score 近30天占比)。"""
    if not review_ids:
        return 0.0, 0.0
    n = len(review_ids)
    sev = (
        sum(
            1
            for rid in review_ids
            if rid in review_map and review_map[rid].rating <= 2
        )
        / n
    )
    rec = (
        sum(
            1
            for rid in review_ids
            if rid in review_map and _is_recent(review_map[rid].date)
        )
        / n
    )
    return round(sev, 2), round(rec, 2)


def _priority(
    severity: float,
    recency: float,
    frequency: float,
    goal_relevance: float,
    text: str = "",
) -> str:
    """优先级打分：score = 0.4*频率 + 0.3*严重度 + 0.2*近期 + 0.1*目标相关。"""
    score = 0.4 * frequency + 0.3 * severity + 0.2 * recency + 0.1 * goal_relevance
    lowered = (text or "").lower()
    if score > 0.7 or any(k in lowered for k in CRITICAL_KEYWORDS):
        return "P0"
    if score >= 0.4:
        return "P1"
    return "P2"


async def build_findings(
    client: LLMClient,
    reviews: list[CleanedReview],
    themes: list[Theme],
    review_themes: list[ReviewTheme],
    goal: str,
) -> list[Finding]:
    """按主题归并 findings；模型不可用时降级为统计型 finding 并明确标注。"""
    review_map = {r.id: r for r in reviews}
    theme_of_review: dict[str, set[str]] = {}
    for rt in review_themes:
        theme_of_review.setdefault(rt.review_id, set()).update(rt.theme_ids)

    total = max(len(reviews), 1)
    findings: list[Finding] = []

    for theme in themes:
        member_ids = [
            rid for rid in review_map if theme.id in theme_of_review.get(rid, set())
        ]
        if not member_ids:
            continue
        members = [review_map[rid] for rid in member_ids]
        member_dicts = [
            {
                "id": r.id,
                "rating": r.rating,
                "body": review_text_for_llm(r),
                "date": r.date,
            }
            for r in members[:40]
        ]

        model_findings: list[dict[str, Any]] = []
        if client.available:
            data = await client.chat_json(
                findings_messages(theme.model_dump(), member_dicts, goal)
            )
            if data and isinstance(data, dict):
                model_findings = data.get("findings", [])
                if not isinstance(model_findings, list):
                    model_findings = []

        if not model_findings:
            sev, rec = _compute_scores(member_ids, review_map)
            findings.append(
                Finding(
                    id=f"F{len(findings) + 1:02d}",
                    theme_id=theme.id,
                    title=f"{theme.name}（统计汇总）",
                    summary=(
                        f"该主题共 {len(member_ids)} 条评论，"
                        f"低分占比 {sev:.0%}，近 30 天占比 {rec:.0%}。"
                    ),
                    review_ids=member_ids,
                    sample_count=len(member_ids),
                    severity_score=sev,
                    recency_score=rec,
                    priority=_priority(sev, rec, len(member_ids) / total, 0.5, theme.name),
                    confidence="low" if len(member_ids) < 2 else "medium",
                    source_kind="stats",
                    assumption=len(member_ids) < 2,
                )
            )
            continue

        for mf in model_findings:
            if not isinstance(mf, dict):
                continue
            support = [
                rid
                for rid in normalize_id_list(mf.get("support_review_ids"))
                if rid in review_map
            ]
            if not support:
                continue
            conflicts = [
                rid
                for rid in normalize_id_list(mf.get("conflict_review_ids"))
                if rid in review_map
            ]
            sev, rec = _compute_scores(support, review_map)
            freq = len(support) / total
            goal_rel = min(1.0, max(0.0, safe_float(mf.get("goal_relevance"), 0.5)))
            conf = str(mf.get("confidence", "medium")).lower()
            if conf not in ("high", "medium", "low"):
                conf = "medium"
            title = str(mf.get("title", theme.name))
            assumption = len(support) < 2
            findings.append(
                Finding(
                    id=f"F{len(findings) + 1:02d}",
                    theme_id=theme.id,
                    title=title,
                    summary=str(mf.get("summary", "")),
                    review_ids=support,
                    sample_count=len(support),
                    severity_score=sev,
                    recency_score=rec,
                    priority=_priority(sev, rec, freq, goal_rel, title),
                    confidence="low" if assumption else conf,
                    conflicts=[f"{rid}（与主结论矛盾）" for rid in conflicts],
                    source_kind="model" if client.available else "stats",
                    assumption=assumption,
                )
            )

    return findings
