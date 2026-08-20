"""PII 脱敏：邮箱 / 电话 / 链接 / 长数字替换为占位符。

只在把评论发送给 LLM 前调用 redact()；本地存储始终保留原文，
满足「脱敏不破坏原始数据、可追溯」的要求。
"""
from __future__ import annotations

import re

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_PHONE_RE = re.compile(r"\+?\d[\d\s()-]{7,}\d")
_LONGNUM_RE = re.compile(r"\d{8,}")


def redact(text: str) -> tuple[str, bool]:
    """返回 (脱敏后文本, 是否发生脱敏)。"""
    if not text:
        return text, False
    new = _EMAIL_RE.sub("[EMAIL]", text)
    new = _URL_RE.sub("[URL]", new)
    new = _PHONE_RE.sub("[PHONE]", new)
    new = _LONGNUM_RE.sub("[NUM]", new)
    return new, new != text


def contains_pii(text: str) -> bool:
    """判断文本是否含 PII（供清洗阶段标记）。"""
    if not text:
        return False
    return bool(
        _EMAIL_RE.search(text)
        or _URL_RE.search(text)
        or _PHONE_RE.search(text)
        or _LONGNUM_RE.search(text)
    )
