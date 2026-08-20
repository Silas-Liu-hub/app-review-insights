"""Search API：获取应用元数据（名称 / 评分 / 当前版本）。"""
from __future__ import annotations

import httpx

from ..config import settings
from ..schemas import AppInfo

LOOKUP_URL = "https://itunes.apple.com/lookup?id={app_id}&country={country}"


async def fetch_app_info(app_id: str, country: str = "us") -> AppInfo | None:
    """通过 lookup 接口获取应用元数据；失败返回 None。"""
    url = LOOKUP_URL.format(app_id=app_id, country=country)
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
    except Exception:  # noqa: BLE001
        return None

    results = data.get("results") or []
    if not results:
        return None
    r = results[0]
    return AppInfo(
        app_id=str(r.get("trackId", app_id)),
        name=r.get("trackName", ""),
        storefront=country,
        rating=r.get("averageUserRating"),
        rating_count=r.get("userRatingCount"),
        version=r.get("version"),
    )
