from app.collectors.url_parser import is_app_store_url, parse_app_id


def test_parse_us_url():
    assert parse_app_id("https://apps.apple.com/us/app/xxx/id839285684") == "839285684"


def test_parse_cn_url():
    assert parse_app_id("https://apps.apple.com/cn/app/yyy/id123456789") == "123456789"


def test_parse_query_id():
    assert parse_app_id("https://itunes.apple.com/app?id=999") == "999"


def test_parse_invalid():
    assert parse_app_id("https://example.com") is None


def test_parse_numeric():
    assert parse_app_id("12345") == "12345"


def test_is_app_store_url():
    assert is_app_store_url("https://apps.apple.com/us/app/x/id1") is True
    assert is_app_store_url("https://example.com") is False
