from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock
import pytest
import requests

from config import HEADERS
from filters.qa_filter import filter_qa_jobs
from sources import dou

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "dou_sample.html"
BASE_URL = "https://jobs.dou" + ".ua"
EXPECTED_URL = f"{BASE_URL}/vacancies/?category=QA"


def _make_response(text: str, status_code: int = 200) -> Mock:
    response = Mock()
    response.text = text
    response.status_code = status_code
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
    else:
        response.raise_for_status.return_value = None
    return response


def _mock_scraper(monkeypatch, response: Mock) -> Mock:
    scraper = Mock()
    scraper.get.return_value = response
    create_scraper = Mock(return_value=scraper)
    monkeypatch.setattr(dou.cloudscraper, "create_scraper", create_scraper)
    return scraper


def test_get_jobs_parses_sample_html_and_normalizes_fields(monkeypatch):
    sample_html = FIXTURE_PATH.read_text(encoding="utf-8")
    scraper = _mock_scraper(monkeypatch, _make_response(sample_html))

    jobs = dou.get_jobs()

    scraper.get.assert_called_once_with(
        EXPECTED_URL,
        headers=HEADERS,
        timeout=15,
    )
    assert len(jobs) == 3

    assert jobs[0] == {
        "title": "Strong Middle JS AQA Engineer",
        "company_name": "StellarsTech",
        "location": "за кордоном, віддалено",
        "url": f"{BASE_URL}/companies/stellarstech/vacancies/1001/",
        "date": "24 грудня",
        "description": "StellarsTech is looking for a Strong Middle JS AQA Engineer for frontend and API testing.",
        "source": "DOU",
    }
    assert [job["url"] for job in jobs] == [
        f"{BASE_URL}/companies/stellarstech/vacancies/1001/",
        f"{BASE_URL}/companies/ajax-systems/vacancies/1002/",
        f"{BASE_URL}/companies/miltech-ua/vacancies/1003/",
    ]


def test_get_jobs_applies_default_company_and_location_when_missing(monkeypatch):
    sample_html = FIXTURE_PATH.read_text(encoding="utf-8")
    _mock_scraper(monkeypatch, _make_response(sample_html))

    jobs = dou.get_jobs()
    minimal_job = jobs[2]

    assert minimal_job["title"] == "Manual QA Engineer (MilTech)"
    assert minimal_job["company_name"] == "DOU Employer"
    assert minimal_job["location"] == "Ukraine"
    assert minimal_job["date"] == "24 грудня"


def test_get_jobs_skips_vacancy_item_without_title_link_and_sets_empty_optional_fields(monkeypatch):
    valid_url = f"{BASE_URL}/companies/valid-co/vacancies/1004/"
    html = f"""
    <ul>
      <li class="l-vacancy">
        <div class="date">24 грудня</div>
        <div class="title">
          <span>Card without a.vt</span>
          <a class="company">Ghost Corp</a>
        </div>
      </li>
      <li class="l-vacancy">
        <div class="title">
          <a class="vt" href="{valid_url}">Valid Manual QA</a>
        </div>
      </li>
    </ul>
    """
    _mock_scraper(monkeypatch, _make_response(html))

    jobs = dou.get_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Valid Manual QA"
    assert jobs[0]["company_name"] == "DOU Employer"
    assert jobs[0]["location"] == "Ukraine"
    assert jobs[0]["url"] == valid_url
    assert jobs[0]["date"] == ""
    assert jobs[0]["description"] == ""


def test_get_jobs_returns_empty_list_when_page_has_no_vacancies(monkeypatch):
    _mock_scraper(monkeypatch, _make_response("<html><body><ul class='lt'></ul></body></html>", status_code=200))

    assert dou.get_jobs() == []


@pytest.mark.parametrize("status_code", [403, 500])
def test_get_jobs_raises_on_http_error(monkeypatch, status_code):
    _mock_scraper(monkeypatch, _make_response("", status_code=status_code))

    with pytest.raises(requests.HTTPError):
        dou.get_jobs()


def test_freshness_filter_parses_dou_ukrainian_date_and_excludes_stale_jobs(monkeypatch):
    sample_html = FIXTURE_PATH.read_text(encoding="utf-8")
    _mock_scraper(monkeypatch, _make_response(sample_html))

    dou_jobs = dou.get_jobs()
    manual_qa_job = dou_jobs[2]  # date="24 грудня"

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 26, 12, 0, tzinfo=tz or timezone.utc)

    monkeypatch.setattr("filters.qa_filter.datetime", FixedDateTime)
    fresh_filtered = filter_qa_jobs([dict(manual_qa_job)])

    assert len(fresh_filtered) == 1
    assert fresh_filtered[0]["title"] == "Manual QA Engineer (MilTech)"
    assert fresh_filtered[0]["date"] == "24 грудня"
    assert fresh_filtered[0]["days_old"] == 2

    class StaleDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 1, 15, 12, 0, tzinfo=tz or timezone.utc)

    monkeypatch.setattr("filters.qa_filter.datetime", StaleDateTime)
    stale_filtered = filter_qa_jobs([dict(manual_qa_job)])

    assert stale_filtered == []
