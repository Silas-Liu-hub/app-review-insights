"""JSON / CSV 评论导入：字段兼容 id/rating/title/body/date/version/author。

缺失字段置空；rating 非法或正文为空的非法行记录错误并跳过，不中断整体导入。
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from ..schemas import Review

FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "review_id", "reviewId"],
    "rating": ["rating", "score", "stars"],
    "title": ["title"],
    "body": ["body", "content", "text", "review"],
    "date": ["date", "updated", "timestamp", "created_at"],
    "version": ["version", "app_version", "appVersion"],
    "author": ["author", "user", "username", "name"],
}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _pick(row: dict[str, Any], aliases: list[str]) -> str:
    for a in aliases:
        if a in row and row[a] is not None:
            return str(row[a]).strip()
    return ""


def _normalize_row(row: dict[str, Any], app_id: str) -> Review | None:
    rating_raw = _pick(row, FIELD_ALIASES["rating"])
    try:
        rating = int(float(rating_raw))
    except (TypeError, ValueError):
        return None
    if not 1 <= rating <= 5:
        return None

    title = _pick(row, FIELD_ALIASES["title"])
    body = _pick(row, FIELD_ALIASES["body"])
    if not body and not title:
        return None

    rid = _pick(row, FIELD_ALIASES["id"])
    author = _pick(row, FIELD_ALIASES["author"])
    date = _pick(row, FIELD_ALIASES["date"])
    if not rid:
        rid = _hash(f"{title}|{body}|{author}|{date}")

    return Review(
        id=rid,
        app_id=app_id,
        rating=rating,
        title=title,
        body=body,
        author=author,
        date=date,
        version=_pick(row, FIELD_ALIASES["version"]) or None,
        source="import",
        raw_hash=_hash(f"{title}\n{body}"),
    )


def load_json_reviews(
    path: Path, app_id: str = "import"
) -> tuple[list[Review], list[str]]:
    """读取 JSON（对象含 reviews/entries/data 键，或顶层数组），返回 (reviews, errors)。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return [], ["json_decode_failed"]

    rows: list[Any]
    if isinstance(data, dict):
        rows = data.get("reviews") or data.get("entries") or data.get("data") or []
        if isinstance(rows, dict):
            rows = [rows]
    elif isinstance(data, list):
        rows = data
    else:
        return [], ["json_root_type_invalid"]

    reviews: list[Review] = []
    errors: list[str] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"row_{i}_not_object")
            continue
        r = _normalize_row(row, app_id)
        if r is None:
            errors.append(f"row_{i}_invalid")
            continue
        reviews.append(r)
    return reviews, errors


def load_csv_reviews(
    path: Path, app_id: str = "import"
) -> tuple[list[Review], list[str]]:
    """读取 CSV，返回 (reviews, errors)。"""
    reviews: list[Review] = []
    errors: list[str] = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                r = _normalize_row(row, app_id)
                if r is None:
                    errors.append(f"row_{i}_invalid")
                    continue
                reviews.append(r)
    except OSError:
        return [], ["csv_open_failed"]
    return reviews, errors
