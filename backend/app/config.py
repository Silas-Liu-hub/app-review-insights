"""配置读取：从项目根 .env 加载 LLM、服务、限速、路径等参数。

所有环境相关配置集中在此，其余模块只依赖 ``settings`` 单例。
LLM 未配置时 ``settings.llm_available`` 为 False，流水线自动降级为确定性统计。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# 目录层级：backend/app/config.py -> backend/ -> 项目根
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")


def _get(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


@dataclass
class Settings:
    host: str = "127.0.0.1"
    port: int = 8000

    # LLM（OpenAI 兼容）
    llm_base_url: str = field(default_factory=lambda: _get("LLM_BASE_URL"))
    llm_api_key: str = field(default_factory=lambda: _get("LLM_API_KEY"))
    llm_model: str = field(default_factory=lambda: _get("LLM_MODEL"))
    llm_temperature: float = 0.2
    llm_timeout: int = 120

    # 采集
    rss_page_delay: float = 0.8
    rss_max_pages: int = 10
    request_timeout: int = 30

    # 路径
    data_dir: Path = BACKEND_DIR / "data"
    cache_dir: Path = BACKEND_DIR / "data" / "cache"
    runs_dir: Path = BACKEND_DIR / "data" / "runs"

    @property
    def llm_available(self) -> bool:
        """是否配置了完整可用的 LLM 凭据。"""
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)

    def __post_init__(self) -> None:
        self.host = _get("HOST", self.host)
        self.port = int(_get("PORT", str(self.port)))
        self.llm_temperature = float(_get("LLM_TEMPERATURE", str(self.llm_temperature)))
        self.llm_timeout = int(_get("LLM_TIMEOUT", str(self.llm_timeout)))
        self.rss_page_delay = float(_get("RSS_PAGE_DELAY", str(self.rss_page_delay)))
        self.rss_max_pages = int(_get("RSS_MAX_PAGES", str(self.rss_max_pages)))

        # 确保运行时目录存在
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
