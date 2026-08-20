"""过滤：剔除空正文与纯 spam（极短且无信息量）评论。"""
from __future__ import annotations

from ..schemas import CleanedReview

MIN_BODY_LEN = 5  # 正文少于该长度（去空白后）视为无信息量 spam
MIN_CJK_LEN = 2  # 中文信息密度高，阈值更小（如「很好」「太差」已有信息量）


def _has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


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
        # 去空白后过短且无信息量 → spam（中文用更小阈值）
        compact = "".join(body.split())
        threshold = MIN_CJK_LEN if _has_cjk(compact) else MIN_BODY_LEN
        if len(compact) < threshold:
            stats["spam"] += 1
            continue
        kept.append(r)
        stats["kept"] += 1
    return kept, stats
