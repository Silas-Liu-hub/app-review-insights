"""pydantic 数据模型：贯穿流水线各阶段的数据结构。

字段设计与 docs/design.md 第 4 章一致；所有模型均为纯数据容器，
不含业务逻辑，便于序列化落盘与前端消费。
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class AppInfo(BaseModel):
    """应用元数据。"""

    app_id: str
    name: str = ""
    storefront: str = "us"
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    version: Optional[str] = None


class Review(BaseModel):
    """原始评论（采集或导入）。"""

    id: str
    app_id: str
    rating: int
    title: str = ""
    body: str = ""
    author: str = ""
    date: str = ""  # ISO 格式
    version: Optional[str] = None
    country: Optional[str] = None
    lang: Optional[str] = None
    source: str = "import"  # rss_mostrecent / rss_mosthelpful / import
    raw_hash: str = ""


class CleanedReview(Review):
    """清洗后的评论，额外标记去重与脱敏状态。"""

    is_duplicate: bool = False
    pii_redacted: bool = False
    redacted_body: Optional[str] = None  # 脱敏后的正文（原文保留在 body）
    translated_body: Optional[str] = None  # 翻译后的正文（原文保留在 body）


def review_text_for_llm(r: "CleanedReview") -> str:
    """发送给 LLM 的正文：译文优先，其次脱敏文本，最后原文。"""
    return r.translated_body or r.redacted_body or r.body


class Theme(BaseModel):
    """动态发现的评论主题。"""

    id: str  # T01, T02...
    name: str
    description: str = ""
    keywords: list[str] = Field(default_factory=list)
    example_review_ids: list[str] = Field(default_factory=list)


class ReviewTheme(BaseModel):
    """单条评论与主题的关联。"""

    review_id: str
    theme_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.0  # 0~1
    excerpt: str = ""  # 支撑摘录


class Finding(BaseModel):
    """归并后的用户问题/洞察。"""

    id: str  # F01...
    theme_id: str
    title: str
    summary: str = ""
    review_ids: list[str] = Field(default_factory=list)  # 支撑评论
    sample_count: int = 0
    severity_score: float = 0.0  # 规则计算
    recency_score: float = 0.0  # 规则计算
    priority: str = "P2"  # P0 / P1 / P2
    confidence: str = "medium"  # high / medium / low
    conflicts: list[str] = Field(default_factory=list)  # 矛盾评论说明
    source_kind: str = "model"  # model / stats / mixed
    assumption: bool = False  # 证据不足时标记


class Requirement(BaseModel):
    """PRD 需求条目。"""

    id: str  # REQ-001
    finding_ids: list[str] = Field(default_factory=list)
    review_ids: list[str] = Field(default_factory=list)
    title: str
    description: str = ""
    priority: str = "P2"
    acceptance_criteria: list[str] = Field(default_factory=list)
    target_version: str = ""


class TestCase(BaseModel):
    """测试用例。"""

    id: str  # TC-001
    requirement_id: str
    review_ids: list[str] = Field(default_factory=list)
    title: str
    preconditions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    expected_result: str = ""


class VersionPlan(BaseModel):
    """版本规划条目。"""

    version: str
    name: str = ""
    goal: str = ""
    requirement_ids: list[str] = Field(default_factory=list)
    rationale: str = ""


class TraceReport(BaseModel):
    """追溯校验报告。"""

    matrix: list[dict[str, Any]] = Field(default_factory=list)  # 需求 × 用例覆盖矩阵
    orphaned_findings: list[str] = Field(default_factory=list)
    unsupported_requirements: list[str] = Field(default_factory=list)
    missing_testcases: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class PipelineEvent(BaseModel):
    """流水线进度事件（通过 SSE 推送）。"""

    run_id: str
    stage: str
    status: str = "running"  # running / done / error / warning
    message: str = ""
    artifacts: dict[str, Any] = Field(default_factory=dict)
    ts: str = ""


class PipelineResult(BaseModel):
    """完整分析结果（落盘为 data/runs/{run_id}.json）。"""

    app: AppInfo
    reviews: list[CleanedReview] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)
    themes: list[Theme] = Field(default_factory=list)
    review_themes: list[ReviewTheme] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    version_plan: list[VersionPlan] = Field(default_factory=list)
    requirements: list[Requirement] = Field(default_factory=list)
    test_cases: list[TestCase] = Field(default_factory=list)
    trace: TraceReport = Field(default_factory=TraceReport)
    meta: dict[str, Any] = Field(default_factory=dict)  # 模型信息、运行时间、缓存标注
