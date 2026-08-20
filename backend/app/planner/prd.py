"""PRD 需求生成：从 findings（含证据）产出需求，校验引用。"""
from __future__ import annotations

from ..llm.client import LLMClient
from ..llm.prompts import requirements_messages
from ..llm.safety import normalize_id_list
from ..schemas import Finding, Requirement


async def generate_requirements(
    client: LLMClient,
    findings: list[Finding],
    review_ids: set[str],
    goal: str,
) -> list[Requirement]:
    """生成需求；模型不可用时降级为「每条 finding 一条需求」。"""
    reqs: list[Requirement] = []

    if not client.available:
        for f in findings:
            reqs.append(
                Requirement(
                    id=f"REQ-{len(reqs) + 1:03d}",
                    finding_ids=[f.id],
                    review_ids=f.review_ids,
                    title=f"解决：{f.title}",
                    description=f.summary,
                    priority=f.priority,
                    acceptance_criteria=["该问题相关评论的反馈得到改善或不再复现"],
                    target_version="",
                )
            )
        return reqs

    data = await client.chat_json(
        requirements_messages([f.model_dump() for f in findings], goal)
    )
    if not data or not isinstance(data, dict):
        return reqs

    finding_ids = {f.id for f in findings}
    requirements_raw = data.get("requirements", [])
    if not isinstance(requirements_raw, list):
        requirements_raw = []
    for item in requirements_raw:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        fids = [
            fid
            for fid in normalize_id_list(item.get("finding_ids"))
            if fid in finding_ids
        ]
        rids = [
            rid
            for rid in normalize_id_list(item.get("review_ids"))
            if rid in review_ids
        ]
        priority = str(item.get("priority", "P2")).upper()
        if priority not in ("P0", "P1", "P2"):
            priority = "P2"
        reqs.append(
            Requirement(
                id=f"REQ-{len(reqs) + 1:03d}",
                finding_ids=fids,
                review_ids=rids,
                title=title,
                description=str(item.get("description", "")),
                priority=priority,
                acceptance_criteria=[
                    str(a) for a in (item.get("acceptance_criteria") or [])
                ],
                target_version="",
            )
        )
    return reqs
