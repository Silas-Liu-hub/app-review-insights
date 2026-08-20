from app.schemas import Finding, Requirement, TestCase
from app.validator.traceability import build_trace_report


def test_trace_all_covered():
    findings = [
        Finding(id="F01", theme_id="T01", title="t", review_ids=["r1"], sample_count=1)
    ]
    reqs = [
        Requirement(id="REQ-001", title="r", finding_ids=["F01"], review_ids=["r1"])
    ]
    cases = [
        TestCase(id="TC-001", requirement_id="REQ-001", title="tc", review_ids=["r1"])
    ]
    trace = build_trace_report({"r1"}, findings, reqs, cases)
    assert trace.orphaned_findings == []
    assert trace.unsupported_requirements == []
    assert trace.missing_testcases == []
    assert trace.matrix[0]["covered"] is True


def test_trace_missing_case():
    findings = [
        Finding(id="F01", theme_id="T01", title="t", review_ids=["r1"], sample_count=1)
    ]
    reqs = [
        Requirement(id="REQ-001", title="r", finding_ids=["F01"], review_ids=["r1"])
    ]
    trace = build_trace_report({"r1"}, findings, reqs, [])
    assert trace.missing_testcases == ["REQ-001"]


def test_trace_orphan_and_unsupported():
    findings = [
        Finding(id="F01", theme_id="T01", title="t", review_ids=["r1"], sample_count=1),
        Finding(id="F02", theme_id="T01", title="orphan", review_ids=["r2"], sample_count=1),
    ]
    reqs = [Requirement(id="REQ-001", title="no-finding")]
    trace = build_trace_report({"r1", "r2"}, findings, reqs, [])
    assert trace.orphaned_findings == ["F01", "F02"]
    assert "REQ-001" in trace.unsupported_requirements


def test_trace_assumptions():
    findings = [
        Finding(
            id="F01", theme_id="T01", title="t", review_ids=["r1"],
            sample_count=1, assumption=True,
        )
    ]
    trace = build_trace_report({"r1"}, findings, [], [])
    assert len(trace.assumptions) == 1
