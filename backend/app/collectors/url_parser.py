"""App Store 链接解析：从 URL 提取数字 appId。"""
from __future__ import annotations

import re

# 标准链接形如 https://apps.apple.com/us/app/xxx/id839285684
_ID_PATH_PATTERN = re.compile(r"/id(\d+)")
# 兼容 ?id=123 形式
_ID_QUERY_PATTERN = re.compile(r"[?&]id=(\d+)")


def parse_app_id(url: str) -> str | None:
    """从 App Store 链接提取数字 appId；无法解析返回 None。"""
    if not url:
        return None
    url = url.strip()
    m = _ID_PATH_PATTERN.search(url) or _ID_QUERY_PATTERN.search(url)
    if m:
        return m.group(1)
    if url.isdigit():
        return url
    return None


def is_app_store_url(url: str) -> bool:
    """判断是否 App Store 相关链接。"""
    return (
        "apps.apple.com" in url
        or "itunes.apple.com" in url
        or parse_app_id(url) is not None
    )
