"""测试用例生成：按需求生成用例，校验 requirement/review 引用。"""
from __future__ import annotations

from ..llm.client import LLMClient
from ..llm.prompts import testcases_messages
from ..llm.safety import normalize_id_list
from ..schemas import Requirement, TestCase


async def generate_testcases(
    client: LLMClient,
    requirements: list[Requirement],
    review_ids: set[str],
) -> list[TestCase]:
    """生成测试用例；模型不可用时降级为「每条需求一个基础用例」。"""
    cases: list[TestCase] = []

    if not client.available:
        for r in requirements:
            cases.append(
                TestCase(
                    id=f"TC-{len(cases) + 1:03d}",
                    requirement_id=r.id,
                    review_ids=r.review_ids,
                    title=f"验证：{r.title}",
                    preconditions=["应用已安装并处于可测试状态"],
                    steps=["复现该需求对应的用户反馈场景", "按验收标准逐一检查"],
                    expected_result="符合验收标准，用户反馈问题得到解决",
                )
            )
        return cases

    data = await client.chat_json(
        testcases_messages([r.model_dump() for r in requirements])
    )
    if not data or not isinstance(data, dict):
        return cases

    req_ids = {r.id for r in requirements}
    test_cases_raw = data.get("test_cases", [])
    if not isinstance(test_cases_raw, list):
        test_cases_raw = []
    for item in test_cases_raw:
        if not isinstance(item, dict):
            continue
        rid = str(item.get("requirement_id", ""))
        if rid not in req_ids:
            continue  # 关联不存在的需求 -> 丢弃
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        cases.append(
            TestCase(
                id=f"TC-{len(cases) + 1:03d}",
                requirement_id=rid,
                review_ids=[
                    x
                    for x in normalize_id_list(item.get("review_ids"))
                    if x in review_ids
                ],
                title=title,
                preconditions=[str(p) for p in (item.get("preconditions") or [])],
                steps=[str(s) for s in (item.get("steps") or [])],
                expected_result=str(item.get("expected_result", "")),
            )
        )
    return cases
