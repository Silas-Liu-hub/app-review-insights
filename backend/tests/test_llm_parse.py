import asyncio

from app.analyzers.classify import classify_reviews
from app.llm.client import LLMClient
from app.schemas import CleanedReview, Theme


def test_parse_json_direct():
    assert LLMClient._parse_json('{"a": 1}') == {"a": 1}


def test_parse_json_code_block():
    assert LLMClient._parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_parse_json_invalid():
    assert LLMClient._parse_json("not json") is None


def test_parse_json_empty():
    assert LLMClient._parse_json(None) is None


class FakeClient:
    """mock 模型：返回含无效 review_id 与无效摘录的输出。"""

    available = True

    async def chat_json(self, messages, **kwargs):
        return {
            "classifications": [
                {
                    "review_id": "r1",
                    "theme_ids": ["T01"],
                    "confidence": 0.9,
                    "excerpt": "crashes",  # 来自原文
                },
                {
                    "review_id": "r999",  # 不存在的评论
                    "theme_ids": ["T01"],
                    "confidence": 0.9,
                    "excerpt": "crashes",
                },
                {
                    "review_id": "r2",
                    "theme_ids": ["T01", "T99"],  # T99 不存在
                    "confidence": 0.8,
                    "excerpt": "never said this",  # 不来自原文
                },
            ]
        }


def test_classify_validates_refs_and_excerpts():
    reviews = [
        CleanedReview(id="r1", app_id="x", rating=1, body="it crashes all the time"),
        CleanedReview(id="r2", app_id="x", rating=2, body="very laggy UI"),
    ]
    themes = [Theme(id="T01", name="崩溃")]
    result = asyncio.run(classify_reviews(FakeClient(), reviews, themes))
    # r999 被剔除；r2 的主题被清理为仅 T01；无效摘录被置空
    assert len(result) == 2
    by_id = {rt.review_id: rt for rt in result}
    assert "r999" not in by_id
    assert by_id["r1"].excerpt == "crashes"
    assert by_id["r2"].theme_ids == ["T01"]
    assert by_id["r2"].excerpt == ""


def test_classify_model_unavailable():
    class UnavailableClient:
        available = False

    reviews = [CleanedReview(id="r1", app_id="x", rating=1, body="x")]
    themes = [Theme(id="T01", name="崩溃")]
    result = asyncio.run(classify_reviews(UnavailableClient(), reviews, themes))
    assert result == []
