"""流水线编排：10 步流水线 + 进度事件推送（SSE 数据源）。"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from .analyzers import classify, findings as findings_mod, stats, topics
from .cleaners import dedup, filter, normalize, pii
from .collectors import rss as rss_collector
from .collectors import search_api, url_parser
from .config import settings
from .llm.client import LLMClient
from .planner import prd, testcases, versions
from .schemas import (
    AppInfo,
    CleanedReview,
    Finding,
    PipelineEvent,
    PipelineResult,
    Requirement,
    Review,
    ReviewTheme,
    TestCase,
    Theme,
)
from .validator import traceability

try:  # 语言检测为可选依赖
    from langdetect import detect as _lang_detect
except Exception:  # noqa: BLE001
    _lang_detect = None


def _annotate_langs(reviews: list[CleanedReview]) -> None:
    """轻量语言标注；失败静默跳过。"""
    if _lang_detect is None:
        return
    for r in reviews:
        text = f"{r.title} {r.body}".strip()
        if not text or len(text) < 10:
            continue
        try:
            r.lang = _lang_detect(text)
        except Exception:  # noqa: BLE001
            pass


def _fallback_themes(reviews: list[CleanedReview]) -> list[Theme]:
    """模型不可用时的评分分组主题（明确标注为统计降级）。"""
    groups = [
        ("低分反馈（1-2 星）", [r for r in reviews if r.rating <= 2]),
        ("中性反馈（3 星）", [r for r in reviews if r.rating == 3]),
        ("好评反馈（4-5 星）", [r for r in reviews if r.rating >= 4]),
    ]
    themes: list[Theme] = []
    i = 1
    for name, rs in groups:
        if not rs:
            continue
        themes.append(
            Theme(
                id=f"T{i:02d}",
                name=name,
                description="评分分组（统计降级，非模型归纳）",
                keywords=[],
                example_review_ids=[r.id for r in rs[:3]],
            )
        )
        i += 1
    return themes


def _fallback_review_themes(
    reviews: list[CleanedReview], themes: list[Theme]
) -> list[ReviewTheme]:
    """按评分映射到降级主题。"""
    tid_by_name = {t.name: t.id for t in themes}
    result: list[ReviewTheme] = []
    for r in reviews:
        name = (
            "低分反馈（1-2 星）"
            if r.rating <= 2
            else ("中性反馈（3 星）" if r.rating == 3 else "好评反馈（4-5 星）")
        )
        tid = tid_by_name.get(name)
        if tid:
            result.append(
                ReviewTheme(review_id=r.id, theme_ids=[tid], confidence=1.0, excerpt="")
            )
    return result


class Pipeline:
    """一次分析任务的编排器；事件通过内部队列供 SSE 消费。"""

    def __init__(self, run_id: str, client: LLMClient | None = None) -> None:
        self.run_id = run_id
        self.events: asyncio.Queue[PipelineEvent] = asyncio.Queue()
        self.client = client or LLMClient()

    async def emit(
        self,
        stage: str,
        status: str,
        message: str,
        artifacts: dict[str, Any] | None = None,
    ) -> None:
        await self.events.put(
            PipelineEvent(
                run_id=self.run_id,
                stage=stage,
                status=status,
                message=message,
                artifacts=artifacts or {},
                ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            )
        )

    async def _translate(self, reviews: list[CleanedReview]) -> None:
        """把非英文评论翻译成英文（原文保留在 body，译文存 translated_body）。"""
        from .llm.prompts import translate_messages

        non_en = [r for r in reviews if r.lang and r.lang != "en" and r.body]
        if not non_en:
            return
        by_id = {r.id: r for r in non_en}
        # 分批翻译，避免单次请求过长
        batch_size = 20
        for start in range(0, len(non_en), batch_size):
            batch = non_en[start : start + batch_size]
            batch_dicts = [
                {"id": r.id, "title": r.title, "body": r.body} for r in batch
            ]
            data = await self.client.chat_json(translate_messages(batch_dicts))
            if not data or not isinstance(data, dict):
                continue
            translations = data.get("translations", [])
            if not isinstance(translations, list):
                continue
            for item in translations:
                if not isinstance(item, dict):
                    continue
                rid = str(item.get("review_id", ""))
                text = str(item.get("translated_body", "")).strip()
                if not text or not rid or rid not in by_id:
                    continue
                by_id[rid].translated_body = text

    async def run(
        self, app_url: str | None, goal: str, options: dict[str, Any] | None = None
    ) -> PipelineResult:
        """从 App Store 链接采集评论并走完流水线。"""
        start = time.time()
        options = options or {}

        # stage 1 定范围
        await self.emit("scope", "running", "确定分析范围")
        app_id = url_parser.parse_app_id(app_url or "")
        if not app_id:
            await self.emit("scope", "error", "无法从链接解析 appId")
            raise ValueError("无法从链接解析 appId")
        await self.emit("scope", "done", f"解析到 appId={app_id}", {"app_id": app_id})

        # stage 2 采集
        await self.emit("collect", "running", "采集评论（官方 RSS）与元数据")
        app_info = await search_api.fetch_app_info(app_id)
        reviews_raw, _rss_meta = await rss_collector.fetch_reviews(app_id)
        if not reviews_raw:
            await self.emit("collect", "error", "未采集到评论（网络受限或该 App 无评论）")
            raise RuntimeError("未采集到评论，请检查网络或改用导入模式")
        await self.emit(
            "collect", "done", f"采集到 {len(reviews_raw)} 条评论", {"total": len(reviews_raw)}
        )

        app = app_info or AppInfo(app_id=app_id)
        return await self._process(app, reviews_raw, goal, options, start, "itunes_rss")

    async def run_import(
        self,
        reviews: list[Review],
        app_id: str,
        goal: str,
        options: dict[str, Any] | None = None,
    ) -> PipelineResult:
        """从导入的评论数据走完流水线。"""
        start = time.time()
        app = AppInfo(app_id=app_id, name=f"导入数据（{app_id}）")
        return await self._process(app, reviews, goal, options or {}, start, "import")

    async def _process(
        self,
        app: AppInfo,
        reviews_raw: list[Review],
        goal: str,
        options: dict[str, Any],
        start: float,
        data_source: str,
    ) -> PipelineResult:
        max_reviews = len(reviews_raw)
        raw_max = options.get("max_reviews")
        if raw_max is not None:
            try:
                parsed = int(raw_max)
            except (TypeError, ValueError):
                parsed = 0
            if parsed > 0:
                max_reviews = parsed
        if len(reviews_raw) > max_reviews:
            reviews_raw = reviews_raw[:max_reviews]

        # stage 3 清洗
        await self.emit("clean", "running", "清洗数据（规范化/去重/脱敏/过滤/语言标注）")
        cleaned: list[CleanedReview] = []
        for r in reviews_raw:
            normalize.normalize_review(r)
            redacted, changed = pii.redact(r.body)
            cleaned.append(
                CleanedReview(
                    **r.model_dump(),
                    is_duplicate=False,
                    pii_redacted=changed,
                    redacted_body=redacted,
                )
            )
        cleaned, dedup_stats = dedup.dedupe(cleaned)
        cleaned, spam_stats = filter.filter_spam(cleaned)
        _annotate_langs(cleaned)
        if options.get("translate") and self.client.available:
            await self._translate(cleaned)
        stats_result = stats.compute_stats(cleaned)
        await self.emit(
            "clean",
            "done",
            f"清洗完成：{len(cleaned)} 条有效评论",
            {"stats": stats_result, "dedup": dedup_stats, "spam": spam_stats},
        )

        # stage 4 动态分类
        await self.emit("classify", "running", "动态主题发现与评论分类")
        themes = await topics.discover_themes(self.client, cleaned)
        review_themes: list[ReviewTheme] = []
        if themes:
            review_themes = await classify.classify_reviews(self.client, cleaned, themes)
        if not themes:
            themes = _fallback_themes(cleaned)
            review_themes = _fallback_review_themes(cleaned, themes)
            await self.emit(
                "classify",
                "warning",
                "模型不可用，降级为评分统计主题（结论以统计为准）",
                {"model": "unavailable"},
            )
        await self.emit(
            "classify",
            "done",
            f"发现 {len(themes)} 个主题",
            {"themes": [t.model_dump() for t in themes]},
        )

        # stage 5 证据评估
        await self.emit("findings", "running", "归并问题并评估证据")
        findings_list = await findings_mod.build_findings(
            self.client, cleaned, themes, review_themes, goal
        )
        await self.emit(
            "findings",
            "done",
            f"生成 {len(findings_list)} 条 findings",
            {"findings": [f.model_dump() for f in findings_list]},
        )

        # stage 6 版本规划 + PRD
        await self.emit("plan", "running", "生成需求与版本规划")
        valid_ids = {r.id for r in cleaned}
        requirements = await prd.generate_requirements(
            self.client, findings_list, valid_ids, goal
        )
        version_plan = versions.plan_versions(requirements)
        await self.emit(
            "plan",
            "done",
            f"生成 {len(requirements)} 条需求",
            {"requirements": [r.model_dump() for r in requirements]},
        )

        # stage 7 测试用例
        await self.emit("testcases", "running", "生成测试用例")
        test_cases = await testcases.generate_testcases(
            self.client, requirements, valid_ids
        )
        await self.emit(
            "testcases", "done", f"生成 {len(test_cases)} 条测试用例"
        )

        # stage 8 追溯校验
        await self.emit("trace", "running", "追溯校验")
        trace = traceability.build_trace_report(
            valid_ids, findings_list, requirements, test_cases
        )
        await self.emit("trace", "done", "追溯校验完成", {"trace": trace.model_dump()})

        # stage 9 进度展示：事件已实时推送
        # stage 10 交付物导出（落盘）
        result = PipelineResult(
            app=app,
            reviews=cleaned,
            stats=stats_result,
            themes=themes,
            review_themes=review_themes,
            findings=findings_list,
            version_plan=version_plan,
            requirements=requirements,
            test_cases=test_cases,
            trace=trace,
            meta={
                "run_id": self.run_id,
                "goal": goal,
                "model": self.client.model if self.client.available else None,
                "model_available": self.client.available,
                "data_source": data_source,
                "duration_s": round(time.time() - start, 2),
                "is_cache": False,
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            },
        )
        result_path = settings.runs_dir / f"{self.run_id}.json"
        result_path.write_text(
            json.dumps(result.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        await self.emit(
            "export", "done", "结果已落盘", {"result_path": str(result_path)}
        )
        await self.emit("__end__", "done", "分析完成")
        return result
