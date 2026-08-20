"""安全层：JSON 修复、引用校验、摘录校验（防幻觉核心）。"""
from __future__ import annotations

import re
from typing import Any, Iterable


def normalize_id_list(value: Any) -> list[str]:
    """把各种形式的 id 输入规范化为字符串列表。"""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [str(v) for v in value]
    return [str(value)]


def validate_review_refs(
    items: list[dict[str, Any]],
    valid_ids: set[str],
    id_fields: Iterable[str] = ("review_id", "review_ids"),
) -> list[dict[str, Any]]:
    """剔除引用了不存在 review_id 的条目，并清理字段内无效 id。

    返回处理后的条目列表（保持原顺序）。
    """
    cleaned: list[dict[str, Any]] = []
    for it in items:
        ok = True
        for f in id_fields:
            if f not in it:
                continue
            raw = it[f]
            if isinstance(raw, list):
                it[f] = [r for r in normalize_id_list(raw) if r in valid_ids]
                if not it[f]:
                    it[f] = []
            else:
                if raw not in valid_ids:
                    ok = False
                    break
        if ok:
            cleaned.append(it)
    return cleaned


def _strip_ws(s: str) -> str:
    return re.sub(r"\s+", "", s)


def is_excerpt_from_text(excerpt: str, text: str) -> bool:
    """宽松校验：摘录（去空白后）是原文（去空白后）的子串。"""
    if not excerpt:
        return False
    e = _strip_ws(excerpt)
    t = _strip_ws(text)
    if not e or not t:
        return False
    return e in t


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
