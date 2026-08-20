"""LLM 动态主题发现：分层抽样后交给模型归纳主题（不预设分类）。"""
from __future__ import annotations

from typing import Any

from ..llm.client import LLMClient
from ..llm.prompts import theme_discovery_messages
from ..llm.safety import normalize_id_list
from ..schemas import CleanedReview, Theme, review_text_for_llm


def sample_reviews(reviews: list[CleanedReview], max_n: int = 60) -> list[CleanedReview]:
    """按评分分层抽样：优先低分（信息量最大），总数不超过 max_n。"""
    low = [r for r in reviews if r.rating <= 2]
    mid = [r for r in reviews if r.rating == 3]
    high = [r for r in reviews if r.rating >= 4]

    out: list[CleanedReview] = []
    half = max_n // 2
    out.extend(low[:half])
    remaining = max_n - len(out)
    out.extend(mid[: max(1, remaining // 4)])
    remaining = max_n - len(out)
    out.extend(high[:remaining])
    return out


def reviews_to_dicts(reviews: list[CleanedReview]) -> list[dict[str, Any]]:
    return [
        {
            "id": r.id,
            "rating": r.rating,
            "title": r.title,
            "body": review_text_for_llm(r),
            "date": r.date,
        }
        for r in reviews
    ]


async def discover_themes(
    client: LLMClient, reviews: list[CleanedReview]
) -> list[Theme]:
    """发现 5~15 个主题；模型不可用或样本不足返回空列表（由调用方降级）。"""
    if not client.available:
        return []
    sample = sample_reviews(reviews)
    if len(sample) < 3:
        return []

    data = await client.chat_json(theme_discovery_messages(reviews_to_dicts(sample)))
    if not data or not isinstance(data, dict):
        return []

    valid_ids = {r.id for r in reviews}
    themes: list[Theme] = []
    themes_raw = data.get("themes", [])
    if not isinstance(themes_raw, list):
        themes_raw = []
    for i, t in enumerate(themes_raw[:15], start=1):
        if not isinstance(t, dict):
            continue
        name = str(t.get("name", "")).strip()
        if not name:
            continue
        themes.append(
            Theme(
                id=f"T{i:02d}",
                name=name,
                description=str(t.get("description", "")),
                keywords=[str(k) for k in (t.get("keywords") or [])],
                example_review_ids=[
                    rid
                    for rid in normalize_id_list(t.get("example_review_ids"))
                    if rid in valid_ids
                ],
            )
        )
    return themes
