"""FastAPI 入口：注册路由、管理后台分析任务、托管前端 dist。"""
from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .collectors import importer, search_api
from .config import PROJECT_ROOT, settings
from .pipeline import Pipeline
from .schemas import PipelineEvent, PipelineResult, Review

app = FastAPI(title="App Review Insights")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 运行注册表：run_id -> {pipeline, result, error}
RUNS: dict[str, dict[str, Any]] = {}
MAX_RUNS = 50  # 注册表上限，超出时移除最早完成的任务（防内存/磁盘泄漏）
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 导入文件上限 50MB


def _prune_runs() -> None:
    """限制注册表与落盘结果的大小，防止长期运行内存/磁盘无限增长。"""
    if len(RUNS) <= MAX_RUNS:
        return
    finished = [
        rid
        for rid, r in RUNS.items()
        if r["result"] is not None or r["error"] is not None
    ]
    excess = len(RUNS) - MAX_RUNS
    for rid in finished[:excess]:
        del RUNS[rid]
        (settings.runs_dir / f"{rid}.json").unlink(missing_ok=True)


class AnalyzeRequest(BaseModel):
    app_url: str | None = None
    goal: str = "订阅转化与可用性"
    options: dict[str, Any] = {}


class ExportRequest(BaseModel):
    run_id: str
    format: str = "markdown"  # markdown / json / csv


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "llm_available": settings.llm_available,
        "model": settings.llm_model or None,
    }


async def _run_task(
    run_id: str, pipeline: Pipeline, coro: Any
) -> None:
    """后台运行任务，捕获异常并写入注册表。"""
    try:
        result = await coro
        RUNS[run_id]["result"] = result
    except Exception as exc:  # noqa: BLE001
        RUNS[run_id]["error"] = str(exc)
        await pipeline.emit("error", "error", str(exc))
        await pipeline.emit("__end__", "error", "分析失败")


@app.post("/api/analyze")
async def analyze(req: AnalyzeRequest) -> dict[str, str]:
    from .collectors.url_parser import parse_app_id

    if not req.app_url or not parse_app_id(req.app_url):
        raise HTTPException(400, "无效的 App Store 链接，请提供含 /id数字 的链接")
    _prune_runs()
    run_id = uuid.uuid4().hex[:12]
    pipeline = Pipeline(run_id)
    RUNS[run_id] = {"pipeline": pipeline, "result": None, "error": None}
    asyncio.create_task(
        _run_task(run_id, pipeline, pipeline.run(req.app_url, req.goal, req.options))
    )
    return {"run_id": run_id}


# 演示模式回放的阶段顺序（跳过采集与 LLM，仅回放进度）
# export 不在此列表：结果落盘后单独 emit，避免重复 done 事件
DEMO_STAGES = [
    ("scope", "确定分析范围"),
    ("collect", "采集评论（演示：读取缓存）"),
    ("clean", "清洗数据（演示：读取缓存）"),
    ("classify", "动态分类（演示：读取缓存）"),
    ("findings", "证据评估（演示：读取缓存）"),
    ("plan", "版本规划 / PRD（演示：读取缓存）"),
    ("testcases", "测试用例（演示：读取缓存）"),
    ("trace", "追溯校验（演示：读取缓存）"),
]


async def _run_demo(run_id: str, pipeline: Pipeline, demo_path: Path) -> None:
    """演示模式：读取预置缓存结果并回放进度事件。"""
    try:
        for stage, msg in DEMO_STAGES:
            await pipeline.emit(stage, "running", msg)
            await asyncio.sleep(0.25)
            await pipeline.emit(stage, "done", msg)
        data = json.loads(demo_path.read_text(encoding="utf-8"))
        result = PipelineResult.model_validate(data)
        result.meta["is_cache"] = True
        result.meta["demo_mode"] = True
        result.meta["run_id"] = run_id
        RUNS[run_id]["result"] = result
        await pipeline.emit("export", "done", "演示完成（结果来自缓存，非实时处理）")
        await pipeline.emit("__end__", "done", "演示完成")
    except Exception as exc:  # noqa: BLE001
        RUNS[run_id]["error"] = str(exc)
        await pipeline.emit("error", "error", str(exc))
        await pipeline.emit("__end__", "error", "演示失败")


@app.post("/api/demo")
async def demo() -> dict[str, str]:
    """演示模式入口：跳过采集与 LLM，直接回放预置缓存结果。"""
    demo_path = PROJECT_ROOT / "sample_data" / "demo_result.json"
    if not demo_path.exists():
        raise HTTPException(500, "演示数据缺失（sample_data/demo_result.json）")
    _prune_runs()
    run_id = uuid.uuid4().hex[:12]
    pipeline = Pipeline(run_id)
    RUNS[run_id] = {"pipeline": pipeline, "result": None, "error": None}
    asyncio.create_task(_run_demo(run_id, pipeline, demo_path))
    return {"run_id": run_id}


@app.post("/api/import")
async def import_data(
    file: UploadFile = File(...),
    goal: str = Form("订阅转化与可用性"),
    app_id: str = Form("import"),
) -> dict[str, Any]:
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"文件过大（上限 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB）")
    suffix = Path(file.filename or "upload.json").suffix.lower()
    tmp = settings.data_dir / f"upload_{uuid.uuid4().hex}{suffix}"
    tmp.write_bytes(content)

    try:
        if suffix == ".csv":
            reviews, errors = importer.load_csv_reviews(tmp, app_id)
        else:
            reviews, errors = importer.load_json_reviews(tmp, app_id)
    finally:
        tmp.unlink(missing_ok=True)  # 用后即删，不残留临时文件

    if not reviews:
        raise HTTPException(400, f"无有效评论数据：{errors}")

    _prune_runs()
    run_id = uuid.uuid4().hex[:12]
    pipeline = Pipeline(run_id)
    RUNS[run_id] = {"pipeline": pipeline, "result": None, "error": None}
    asyncio.create_task(
        _run_task(run_id, pipeline, pipeline.run_import(reviews, app_id, goal, {}))
    )
    return {"run_id": run_id, "imported": len(reviews), "errors": errors}


@app.get("/api/runs/{run_id}/events")
async def events(run_id: str) -> StreamingResponse:
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    pipeline: Pipeline = run["pipeline"]

    async def gen() -> AsyncIterator[str]:
        while True:
            try:
                ev: PipelineEvent = await asyncio.wait_for(
                    pipeline.events.get(), timeout=2.0
                )
                yield f"data: {json.dumps(ev.model_dump(), ensure_ascii=False)}\n\n"
                if ev.stage == "__end__":
                    break
            except asyncio.TimeoutError:
                if run["result"] is not None or run["error"] is not None:
                    yield 'data: {"stage": "__end__", "status": "done"}\n\n'
                    break

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/runs/{run_id}/result")
async def get_result(run_id: str) -> dict[str, Any]:
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    if run["result"] is not None:
        return run["result"].model_dump()
    if run["error"]:
        raise HTTPException(500, run["error"])
    raise HTTPException(202, "still running")


@app.post("/api/export")
async def export_result(req: ExportRequest) -> dict[str, Any]:
    from .export import exporter

    run = RUNS.get(req.run_id)
    if not run or run["result"] is None:
        raise HTTPException(404, "result not found")

    result = run["result"]
    fmt = req.format.lower()
    if fmt == "json":
        return {"format": "json", "content": exporter.export_json(result)}
    if fmt == "csv":
        return {"format": "csv", "files": exporter.export_csv(result)}
    return {"format": "markdown", "content": exporter.export_markdown(result)}


@app.get("/api/apps/{app_id}/meta")
async def app_meta(app_id: str) -> dict[str, Any]:
    info = await search_api.fetch_app_info(app_id)
    if not info:
        raise HTTPException(404, "app not found")
    return info.model_dump()


# 托管前端构建产物（若已构建）
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
