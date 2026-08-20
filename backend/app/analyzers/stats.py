"""确定性统计：评分分布、均值、时间/语言分布等（纯规则，不含 LLM）。

统计结论与模型结论在结果中通过 source_kind 区分。
"""
from __future__ import annotations

import datetime
from collections import Counter
from typing import Any

from ..schemas import CleanedReview


def _parse_dt(date_str: str) -> datetime.datetime | None:
    try:
        dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    # 无时区信息按 UTC 处理，避免 naive/aware 相减崩溃
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt


def compute_stats(reviews: list[CleanedReview]) -> dict[str, Any]:
    """计算评论基础统计。"""
    total = len(reviews)
    if total == 0:
        return {"total": 0}

    ratings = [r.rating for r in reviews]
    avg = sum(ratings) / total
    dist = {str(k): v for k, v in sorted(Counter(ratings).items())}

    now = datetime.datetime.now(datetime.timezone.utc)
    recent = sum(1 for r in reviews if (dt := _parse_dt(r.date)) and (now - dt).days <= 30)

    langs = Counter(r.lang for r in reviews if r.lang)

    return {
        "total": total,
        "avg_rating": round(avg, 2),
        "rating_distribution": dist,
        "low_rating_count": sum(1 for x in ratings if x <= 2),
        "high_rating_count": sum(1 for x in ratings if x >= 4),
        "recent_30d_count": recent,
        "language_distribution": dict(langs),
    }
