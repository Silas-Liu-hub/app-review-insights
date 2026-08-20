"""字段规范化：Unicode NFKC（含全半角统一）、连续空白合并、rating 校验。"""
from __future__ import annotations

import re
import unicodedata

from ..schemas import Review

_WS_RE = re.compile(r"[ \t]+")
_NEWLINE_RE = re.compile(r"[\r\n]+")


def normalize_text(text: str) -> str:
    """NFKC 规范化 + 换行/空白合并 + 首尾去空白。"""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _NEWLINE_RE.sub("\n", text)
    text = _WS_RE.sub(" ", text)
    return text.strip()


def clamp_rating(rating: int) -> int:
    """将评分约束到 1~5。"""
    return max(1, min(5, rating))


def normalize_review(review: Review) -> Review:
    """原地规范化单条评论的文本字段。"""
    review.title = normalize_text(review.title)
    review.body = normalize_text(review.body)
    review.author = normalize_text(review.author)
    review.rating = clamp_rating(review.rating)
    review.version = normalize_text(review.version) if review.version else None
    return review
