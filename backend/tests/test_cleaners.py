from app.cleaners.dedup import dedupe
from app.cleaners.normalize import normalize_text
from app.cleaners.pii import contains_pii, redact
from app.schemas import CleanedReview


def make_review(rid, body, author="a", raw_hash="h1"):
    return CleanedReview(
        id=rid, app_id="x", rating=3, body=body, author=author,
        date="2026-08-01", raw_hash=raw_hash,
    )


def test_dedupe_exact():
    r1 = make_review("1", "x")
    r2 = make_review("1", "x")
    out, stats = dedupe([r1, r2])
    assert len(out) == 1
    assert stats["exact_dup"] == 1


def test_dedupe_near():
    r1 = make_review("1", "x", author="a")
    r2 = make_review("2", "x", author="a")
    out, stats = dedupe([r1, r2])
    assert len(out) == 2
    assert out[1].is_duplicate is True
    assert stats["near_dup"] == 1


def test_redact_email():
    text, changed = redact("contact me at foo@bar.com please")
    assert "[EMAIL]" in text
    assert changed is True


def test_redact_url():
    text, changed = redact("visit https://example.com/page now")
    assert "[URL]" in text
    assert changed is True


def test_redact_no_pii():
    text, changed = redact("great app, love it")
    assert text == "great app, love it"
    assert changed is False


def test_contains_pii():
    assert contains_pii("email foo@bar.com") is True
    assert contains_pii("no pii here") is False


def test_normalize_whitespace():
    assert normalize_text("  hello   world \n") == "hello world"


def test_normalize_fullwidth():
    # 全角字符经 NFKC 转半角
    assert normalize_text("Ｈｅｌｌｏ") == "Hello"
