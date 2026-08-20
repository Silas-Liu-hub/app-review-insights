"""追溯校验：review -> finding -> requirement -> test_case 链完整性检查。"""
from __future__ import annotations

from ..schemas import Finding, Requirement, TestCase, TraceReport


def build_trace_report(
    review_ids: set[str],
    findings: list[Finding],
    requirements: list[Requirement],
    test_cases: list[TestCase],
) -> TraceReport:
    """构建覆盖矩阵，并检查孤儿/无支撑/缺失用例等。"""
    case_by_req: dict[str, list[str]] = {r.id: [] for r in requirements}
    for tc in test_cases:
        if tc.requirement_id in case_by_req:
            case_by_req[tc.requirement_id].append(tc.id)

    matrix = [
        {
            "requirement_id": r.id,
            "title": r.title,
            "finding_ids": r.finding_ids,
            "review_ids": r.review_ids,
            "test_case_ids": case_by_req.get(r.id, []),
            "covered": bool(case_by_req.get(r.id)),
        }
        for r in requirements
    ]

    # 孤儿 finding：未被任何需求引用
    cited_findings = {fid for r in requirements for fid in r.finding_ids}
    orphaned_findings = [f.id for f in findings if f.id not in cited_findings]

    # 无 finding 支撑的需求
    unsupported = [r.id for r in requirements if not r.finding_ids]
    # 无 review 支撑的需求
    unsupported += [
        r.id for r in requirements if r.id not in unsupported and not r.review_ids
    ]

    missing_testcases = [r.id for r in requirements if not case_by_req.get(r.id)]

    assumptions = [
        f"finding {f.id}（{f.title}）证据不足" for f in findings if f.assumption
    ]

    return TraceReport(
        matrix=matrix,
        orphaned_findings=orphaned_findings,
        unsupported_requirements=list(dict.fromkeys(unsupported)),
        missing_testcases=missing_testcases,
        assumptions=assumptions,
    )
