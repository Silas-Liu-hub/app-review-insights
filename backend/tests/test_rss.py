import pytest

from app.collectors.rss import parse_rss_reviews

# 模拟 iTunes RSS 响应（缓存 fixture）：首个 entry 为应用信息，其后为评论
RSS_SAMPLE = {
    "feed": {
        "entry": [
            {
                "im:name": {"label": "Demo App"},
                "id": {"label": "urn:uuid:app"},
                "title": {"label": "Demo App"},
                "summary": {"label": "app info"},
            },
            {
                "im:rating": {"label": "5"},
                "id": {"label": "111"},
                "author": {"name": {"label": "alice"}},
                "title": {"label": "Great"},
                "content": {"label": "Really good app"},
                "im:version": {"label": "1.2.3"},
                "updated": {"label": "2026-08-01T00:00:00-07:00"},
            },
            {
                "im:rating": {"label": "1"},
                "id": {"label": "222"},
                "author": {"name": {"label": "bob"}},
                "title": {"label": "Crashes"},
                "content": {"label": "App crashes constantly"},
                "im:version": {"label": "1.2.3"},
                "updated": {"label": "2026-08-02T00:00:00-07:00"},
            },
        ]
    }
}


@pytest.fixture
def rss_sample():
    return RSS_SAMPLE


def test_parse_rss_reviews(rss_sample):
    reviews = parse_rss_reviews(rss_sample, "test-app", "rss_mostrecent")
    assert len(reviews) == 2  # 应用信息 entry 被跳过
    assert reviews[0].id == "111"
    assert reviews[0].rating == 5
    assert reviews[0].author == "alice"
    assert reviews[0].version == "1.2.3"
    assert reviews[0].source == "rss_mostrecent"
    assert reviews[1].rating == 1


def test_parse_rss_skips_app_entry(rss_sample):
    reviews = parse_rss_reviews(rss_sample, "test-app", "rss_mostrecent")
    ids = [r.id for r in reviews]
    assert "urn:uuid:app" not in ids


def test_parse_rss_empty():
    assert parse_rss_reviews({"feed": {"entry": []}}, "x", "rss_mostrecent") == []
