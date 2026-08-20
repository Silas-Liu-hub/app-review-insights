import json

from app.collectors.importer import load_csv_reviews, load_json_reviews


def test_load_json_reviews(tmp_path):
    data = {
        "reviews": [
            {"id": "r1", "rating": 5, "title": "t", "body": "good app"},
            {"id": "r2", "rating": 1, "body": "bad"},
        ]
    }
    p = tmp_path / "t.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    reviews, errors = load_json_reviews(p, "test")
    assert len(reviews) == 2
    assert reviews[0].id == "r1"
    assert errors == []


def test_load_json_invalid_rating_skipped(tmp_path):
    data = {"reviews": [{"id": "r1", "rating": 9, "body": "x"}]}
    p = tmp_path / "t.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    reviews, errors = load_json_reviews(p, "test")
    assert reviews == []
    assert len(errors) == 1


def test_load_csv(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text(
        "id,rating,title,body\nr1,5,good,works well\nr2,2,bad,crash\n",
        encoding="utf-8",
    )
    reviews, errors = load_csv_reviews(p, "test")
    assert len(reviews) == 2
    assert reviews[0].rating == 5
    assert errors == []


def test_load_json_top_level_array(tmp_path):
    data = [{"id": "a1", "rating": 3, "body": "ok"}]
    p = tmp_path / "t.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    reviews, errors = load_json_reviews(p, "test")
    assert len(reviews) == 1
    assert reviews[0].id == "a1"
