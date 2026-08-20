"""版本规划：按优先级把需求拆分到 v1.1 修复 / v1.2 改进 / v2.0 新功能。"""
from __future__ import annotations

from ..schemas import Requirement, VersionPlan


def plan_versions(requirements: list[Requirement]) -> list[VersionPlan]:
    """规则驱动的版本拆分：P0 -> v1.1，P1 -> v1.2，P2 -> v2.0。"""
    buckets: dict[str, list[Requirement]] = {
        "v1.1": [],
        "v1.2": [],
        "v2.0": [],
    }
    for r in requirements:
        if r.priority == "P0":
            buckets["v1.1"].append(r)
        elif r.priority == "P1":
            buckets["v1.2"].append(r)
        else:
            buckets["v2.0"].append(r)

    meta = {
        "v1.1": ("修复版", "优先修复 P0 严重问题（崩溃/付费等）"),
        "v1.2": ("改进版", "优化体验，处理 P1 问题"),
        "v2.0": ("新功能版", "新增 P2 需求与长期改进"),
    }

    plans: list[VersionPlan] = []
    for ver in ("v1.1", "v1.2", "v2.0"):
        rs = buckets[ver]
        if not rs:
            continue
        name, goal = meta[ver]
        plans.append(
            VersionPlan(
                version=ver,
                name=name,
                goal=goal,
                requirement_ids=[r.id for r in rs],
                rationale=f"包含 {len(rs)} 条优先级 {ver} 对应的需求。",
            )
        )
    return plans
