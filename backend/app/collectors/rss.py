"""官方 RSS 评论采集：无需 API key，每页最多 50 条，默认最多 10 页/排序。

接口：https://itunes.apple.com/{storefront}/rss/customerreviews/page={n}/id={appId}/sortby={sort}/json
局限（如实披露）：每种排序最多约 500 条，两种排序合并约 1000 条。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from ..schemas import Review

RSS_URL = (
    "https://itunes.apple.com/{storefront}/rss/customerreviews/"
    "page={page}/id={app_id}/sortby={sortby}/json"
)
SORT_KEYS = ("mostrecent", "mosthelpful")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


async def _fetch_json(
    client: httpx.AsyncClient, url: str, *, retries: int = 3
) -> dict[str, Any] | None:
    """带指数退避的 JSON 获取；彻底失败返回 None。"""
    for attempt in range(retries):
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()
        except Exception:  # noqa: BLE001
            await asyncio.sleep(2 ** attempt)
    return None


def parse_rss_reviews(data: dict[str, Any], app_id: str, source: str) -> list[Review]:
    """把单页 RSS JSON 解析为 Review 列表（字段映射见 docs/data-source.md）。"""
    reviews: list[Review] = []
    feed = data.get("feed") or {}
    for entry in feed.get("entry", []):
        rating_label = ((entry.get("im:rating") or {}).get("label")) or ""
        if not rating_label:
            continue  # 首个 entry 为应用自身信息，无评分，跳过
        try:
            rating = int(float(rating_label))
        except (TypeError, ValueError):
            continue

        eid = (entry.get("id") or {}).get("label", "")
        author = ((entry.get("author") or {}).get("name") or {}).get("label", "")
        title = (entry.get("title") or {}).get("label", "")
        body = (entry.get("content") or {}).get("label", "")
        version = ((entry.get("im:version") or {}).get("label")) or None
        date = (entry.get("updated") or {}).get("label", "")
        body_plus_title = f"{title}\n{body}"

        reviews.append(
            Review(
                id=eid or _hash(body_plus_title + author + date),
                app_id=app_id,
                rating=rating,
                title=title,
                body=body,
                author=author,
                date=date,
                version=version,
                source=source,
                raw_hash=_hash(body_plus_title),
            )
        )
    return reviews


async def fetch_reviews(
    app_id: str,
    storefront: str = "us",
    max_pages: int | None = None,
    cache_dir: Path | None = None,
) -> tuple[list[Review], dict[str, Any]]:
    """采集两种排序的评论并落盘缓存，返回 (reviews, meta)。"""
    max_pages = max_pages or settings.rss_max_pages
    cache_dir = cache_dir or (settings.cache_dir / app_id)
    cache_dir.mkdir(parents=True, exist_ok=True)

    all_reviews: list[Review] = []
    meta: dict[str, Any] = {
        "source": "itunes_rss",
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "storefront": storefront,
        "max_pages": max_pages,
        "pages": [],
        "errors": [],
    }

    async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
        for sortby in SORT_KEYS:
            for page in range(1, max_pages + 1):
                url = RSS_URL.format(
                    storefront=storefront, page=page, app_id=app_id, sortby=sortby
                )
                data = await _fetch_json(client, url)
                if data is None:
                    meta["errors"].append(
                        {"sortby": sortby, "page": page, "error": "fetch_failed"}
                    )
                    continue

                cache_file = cache_dir / f"raw_{sortby}_{page}.json"
                cache_file.write_text(
                    json.dumps(data, ensure_ascii=False), encoding="utf-8"
                )

                reviews = parse_rss_reviews(data, app_id, source=f"rss_{sortby}")
                if not reviews:
                    break  # 该排序已无更多页
                all_reviews.extend(reviews)
                meta["pages"].append(
                    {"sortby": sortby, "page": page, "count": len(reviews)}
                )
                await asyncio.sleep(settings.rss_page_delay)

    meta["total"] = len(all_reviews)
    (cache_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return all_reviews, meta
