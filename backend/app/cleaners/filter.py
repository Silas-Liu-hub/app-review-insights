"""过滤：剔除空正文与纯 spam（极短且无信息量）评论。"""
from __future__ import annotations

from ..schemas import CleanedReview

MIN_BODY_LEN = 5  # 正文少于该长度（去空白后）视为无信息量 spam


def filter_spam(
    reviews: list[CleanedReview],
) -> tuple[list[CleanedReview], dict[str, int]]:
    """剔除空正文与极短 spam，返回 (保留列表, 统计)。"""
    kept: list[CleanedReview] = []
    stats = {"empty": 0, "spam": 0, "kept": 0}
    for r in reviews:
        body = (r.body or "").strip()
        title = (r.title or "").strip()
        if not body and not title:
            stats["empty"] += 1
            continue
        # 去空白后过短且无信息量 → spam
        compact = "".join(body.split())
        if len(compact) < MIN_BODY_LEN:
            stats["spam"] += 1
            continue
        kept.append(r)
        stats["kept"] += 1
    return kept, stats
