"""去重：先按 id 精确去重，再按 (author, raw_hash, date) 标记近似重复。"""
from __future__ import annotations

from ..schemas import CleanedReview


def dedupe(reviews: list[CleanedReview]) -> tuple[list[CleanedReview], dict[str, int]]:
    """返回 (去重后列表, 统计)。近似重复仅标记 is_duplicate，仍保留以供追溯。"""
    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str, str]] = set()
    result: list[CleanedReview] = []
    stats = {"exact_dup": 0, "near_dup": 0, "kept": 0}

    for r in reviews:
        if r.id in seen_ids:
            stats["exact_dup"] += 1
            continue
        seen_ids.add(r.id)

        # 无日期信息时无法判定「近」，跳过近似重复判定
        if r.date:
            # 近似重复键：同一作者 + 相同正文哈希 + 同一日期
            key = (r.author, r.raw_hash, r.date[:10])
            if key in seen_keys:
                r.is_duplicate = True
                stats["near_dup"] += 1
            else:
                seen_keys.add(key)

        result.append(r)
        stats["kept"] += 1

    return result, stats
