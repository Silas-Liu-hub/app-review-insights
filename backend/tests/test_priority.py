from app.analyzers.findings import _priority


def test_priority_p0_crash_keyword():
    assert _priority(0.2, 0.2, 0.1, 0.5, "app crashes on launch") == "P0"


def test_priority_p0_payment_keyword():
    assert _priority(0.1, 0.1, 0.1, 0.1, "subscription charge issue") == "P0"


def test_priority_p0_high_score():
    assert _priority(0.9, 0.9, 0.9, 0.9) == "P0"


def test_priority_p1():
    assert _priority(0.5, 0.5, 0.5, 0.5) == "P1"


def test_priority_p2():
    assert _priority(0.1, 0.1, 0.1, 0.1) == "P2"


def test_priority_score_formula():
    # score = 0.4*freq + 0.3*sev + 0.2*rec + 0.1*goal = 0.4 -> P1 边界
    assert _priority(0.3, 0.3, 0.5, 1.0) in ("P1", "P0")
