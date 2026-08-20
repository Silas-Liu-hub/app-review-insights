"""LLM 评论分类 + 引用/摘录校验（防幻觉）。"""
from __future__ import annotations

from typing import Any

from ..llm.client import LLMClient
from ..llm.prompts import classify_messages
from ..llm.safety import is_excerpt_from_text, normalize_id_list, safe_float
from ..schemas import CleanedReview, ReviewTheme, Theme, review_text_for_llm

BATCH_SIZE = 15


async def classify_reviews(
    client: LLMClient, reviews: list[CleanedReview], themes: list[Theme]
) -> list[ReviewTheme]:
    """把每条评论归到主题；review_id 必须存在，excerpt 必须来自原文。"""
    if not client.available or not themes:
        return []

    theme_ids = {t.id for t in themes}
    valid_ids = {r.id for r in reviews}
    review_map = {r.id: r for r in reviews}
    result: list[ReviewTheme] = []

    for start in range(0, len(reviews), BATCH_SIZE):
        batch = reviews[start : start + BATCH_SIZE]
        dicts = [
            {"id": r.id, "rating": r.rating, "body": review_text_for_llm(r)}
            for r in batch
        ]
        data = await client.chat_json(
            classify_messages(dicts, [t.model_dump() for t in themes])
        )
        if not data or not isinstance(data, dict):
            continue

        classifications = data.get("classifications", [])
        if not isinstance(classifications, list):
            continue
        for item in classifications:
            if not isinstance(item, dict):
                continue
            rid = str(item.get("review_id", ""))
            if rid not in valid_ids:
                continue  # 引用不存在的评论 -> 丢弃
            tids = [
                tid
                for tid in normalize_id_list(item.get("theme_ids"))
                if tid in theme_ids
            ]
            excerpt = str(item.get("excerpt", ""))
            # 摘录校验基于发送给 LLM 的同一份文本（译文/脱敏文本），避免校验错位
            body = review_text_for_llm(review_map[rid])
            if not is_excerpt_from_text(excerpt, body):
                excerpt = ""  # 摘录不来自原文 -> 丢弃摘录，避免编造
            conf = safe_float(item.get("confidence"), 0.5)
            conf = min(1.0, max(0.0, conf))
            result.append(
                ReviewTheme(
                    review_id=rid,
                    theme_ids=tids,
                    confidence=conf,
                    excerpt=excerpt,
                )
            )
    return result
