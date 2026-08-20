"""OpenAI 兼容 LLM 客户端：base_url / api_key / model 全部来自 .env。

支持任意 OpenAI 兼容端点（OpenAI / DeepSeek / Qwen / GLM 等）。
未配置凭据时 ``available`` 为 False，调用方应走降级逻辑。
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from ..config import settings


class LLMClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        timeout: int | None = None,
    ) -> None:
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.api_key = api_key or settings.llm_api_key
        self.model = model or settings.llm_model
        self.temperature = (
            temperature if temperature is not None else settings.llm_temperature
        )
        self.timeout = timeout or settings.llm_timeout

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        retries: int = 2,
    ) -> Any | None:
        """调用 /chat/completions 并解析 JSON 输出。

        解析失败 -> 提取 ```json 代码块 -> 再失败重试 -> 最终返回 None。
        """
        if not self.available:
            return None

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "response_format": {"type": "json_object"},
        }

        last_content: str | None = None
        for _ in range(retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(url, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                last_content = data["choices"][0]["message"]["content"]
            except Exception:  # noqa: BLE001
                continue

            parsed = self._parse_json(last_content)
            if parsed is not None:
                return parsed
        return None

    @staticmethod
    def _parse_json(content: str | None) -> Any | None:
        if not content:
            return None
        # 直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass
        # 提取 ```json 代码块
        if "```" in content:
            start = content.find("```")
            end = content.find("```", start + 3)
            if end != -1:
                block = content[start + 3 : end].strip()
                if block.lower().startswith("json"):
                    block = block[4:].strip()
                try:
                    return json.loads(block)
                except json.JSONDecodeError:
                    return None
        return None
