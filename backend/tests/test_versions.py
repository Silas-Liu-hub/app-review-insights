from app.planner.versions import plan_versions
from app.schemas import Requirement


def make_req(rid, priority):
    return Requirement(id=rid, title=f"t{rid}", priority=priority)


def test_plan_versions_buckets():
    reqs = [
        make_req("REQ-001", "P0"),
        make_req("REQ-002", "P1"),
        make_req("REQ-003", "P2"),
    ]
    plans = plan_versions(reqs)
    by_ver = {p.version: p for p in plans}
    assert by_ver["v1.1"].requirement_ids == ["REQ-001"]
    assert by_ver["v1.2"].requirement_ids == ["REQ-002"]
    assert by_ver["v2.0"].requirement_ids == ["REQ-003"]


def test_plan_versions_skips_empty():
    reqs = [make_req("REQ-001", "P1")]
    plans = plan_versions(reqs)
    assert [p.version for p in plans] == ["v1.2"]
