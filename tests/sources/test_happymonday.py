from unittest.mock import patch
import pytest

from sources import happymonday


def _make_item(vac_id, title="Manual QA Engineer", is_remote=True, city="Kyiv", category="qa"):
    return {
        "title": title,
        "url": f"https://happymonday.ua/jobs/{vac_id}?utm_source=feed",
        "job_format": ["remote"] if is_remote else ["office"],
        "categories": [{"name": category.upper(), "slug": category}],
        "company": {"name": "TestCorp"},
        "cities": [{"name": city}] if city else [],
        "published_at": "2027-01-01T10:00:00+02:00",
        "description": "<p>Manual testing of mobile apps</p>",
    }


def test_happymonday_pagination_and_deduplication():
    pages = {
        1: {
            "data": [
                _make_item(101, "Manual QA Engineer"),
                _make_item(102, "Backend Developer", category="backend"),  # non-QA filtered out
                _make_item(103, "Mobile QA", is_remote=False),  # office filtered out
            ],
            "meta": {"total": 250},  # 3 pages with per_page=100
        },
        2: {
            "data": [
                _make_item(101, "Manual QA Engineer"),  # duplicate from page 1
                _make_item(201, "QA Engineer"),
            ],
            "meta": {"total": 250},
        },
        3: {
            "data": [
                _make_item(301, "Software Tester", city=""),
            ],
            "meta": {"total": 250},
        },
    }

    def fake_fetch(url, params, headers):
        return pages[params["page"]]

    with patch.object(happymonday, "_fetch_json", side_effect=fake_fetch):
        jobs = happymonday.get_jobs()

    assert len(jobs) == 3
    assert [j["url"] for j in jobs] == [
        "https://happymonday.ua/jobs/101",
        "https://happymonday.ua/jobs/201",
        "https://happymonday.ua/jobs/301",
    ]
    assert jobs[0]["location"] == "Remote (Kyiv)"
    assert jobs[2]["location"] == "Ukraine / Remote"


def test_happymonday_raises_when_subsequent_page_fails():
    def fake_fetch(url, params, headers):
        if params["page"] == 1:
            return {
                "data": [_make_item(101, "Manual QA Engineer")],
                "meta": {"total": 200},
            }
        raise RuntimeError("HTTP 503 Service Unavailable")

    with patch.object(happymonday, "_fetch_json", side_effect=fake_fetch):
        with pytest.raises(RuntimeError, match="503"):
            happymonday.get_jobs()
