from datetime import date
from pathlib import Path
from sources.devbg import DEVBG_BASE_URL, parse_bg_date, parse_devbg_html

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "devbg_sample.html"


def test_parse_bg_date_same_year():
    ref = date(2026, 12, 27)
    assert parse_bg_date("25 дек.", today=ref) == "2026-12-25"
    assert parse_bg_date("27 ное.", today=ref) == "2026-11-27"


def test_parse_bg_date_tomorrow_timezone_tolerance():
    ref = date(2026, 12, 27)
    assert parse_bg_date("28 дек.", today=ref) == "2026-12-28"
    assert parse_bg_date("29 дек.", today=ref) == "2025-12-29"


def test_parse_bg_date_previous_year_rollover():
    ref = date(2027, 1, 5)
    assert parse_bg_date("25 дек.", today=ref) == "2026-12-25"


def test_parse_bg_date_invalid():
    assert parse_bg_date("") == ""
    assert parse_bg_date("invalid") == ""


def test_parse_devbg_html():
    html = FIXTURE_PATH.read_text(encoding="utf-8")
    jobs = parse_devbg_html(html, today=date(2026, 12, 27))

    assert len(jobs) == 2

    assert jobs[0] == {
        "title": "QA Engineer (f/m/d) @ A1 Competence Delivery Center",
        "company_name": "A1 Bulgaria",
        "location": "София, Bulgaria",
        "url": DEVBG_BASE_URL + "/company/jobads/a1-qa-engineer/",
        "date": "2026-12-25",
        "source": "DEV.BG",
    }

    assert jobs[1] == {
        "title": "QA Manual Engineer",
        "company_name": "Xebia",
        "location": "Fully Remote, Bulgaria",
        "url": DEVBG_BASE_URL + "/company/jobads/xebia-qa-manual/",
        "date": "2026-12-22",
        "source": "DEV.BG",
    }
