from pathlib import Path
from unittest.mock import Mock
import xml.etree.ElementTree as ET
import pytest
import requests

from config import HEADERS
from sources import djinni

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "djinni_sample.xml"
EXPECTED_URL = "https://djinni.co" + "/jobs/rss/?primary_keyword=QA"


def _make_response(content: bytes, status_code: int = 200) -> Mock:
    response = Mock()
    response.content = content
    response.status_code = status_code
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
    else:
        response.raise_for_status.return_value = None
    return response


def _wrap_rss_item(
    title: str,
    link: str = "https://djinni.co",
    pub_date: str = "Thu, 24 Dec 2026 12:00:00 +0200",
    description: str = "Remote QA role",
) -> bytes:
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>{title}</title>
      <link>{link}</link>
      <pubDate>{pub_date}</pubDate>
      <description>{description}</description>
    </item>
  </channel>
</rss>"""
    return xml.encode("utf-8")


def test_get_jobs_parses_sample_rss_and_normalizes_fields(monkeypatch):
    sample_xml = FIXTURE_PATH.read_bytes()
    mock_get = Mock(return_value=_make_response(sample_xml))
    monkeypatch.setattr(djinni.requests, "get", mock_get)

    jobs = djinni.get_jobs()

    mock_get.assert_called_once_with(
        EXPECTED_URL,
        headers=HEADERS,
        timeout=15,
    )
    assert len(jobs) == 3

    assert jobs[0] == {
        "title": "Manual QA Engineer (Payments, FinTech)",
        "company_name": "Djinni Employer",
        "location": "Ukraine / Remote",
        "url": "https://djinni.co/jobs/1-manual-qa/",
        "date": "Thu, 24 Dec 2026 12:40:39 +0200",
        "description": "<p>Шукаємо Manual QA Engineer у продуктову команду сервісу криптообміну.</p>",
        "source": "Djinni",
    }
    assert [job["title"] for job in jobs] == [
        "Manual QA Engineer (Payments, FinTech)",
        "Senior QA Engineer (Server)",
        "Junior Manual QA Engineer (Device)",
    ]
    assert [job["url"] for job in jobs] == [
        "https://djinni.co/jobs/1-manual-qa/",
        "https://djinni.co/jobs/2-senior-qa/",
        "https://djinni.co/jobs/3-junior-qa/",
    ]


@pytest.mark.parametrize(
    ("raw_title", "expected_title", "expected_company"),
    [
        ("Middle QA Engineer at Ajax Systems", "Middle QA Engineer", "Ajax Systems"),
        ("QA Engineer at Checkout Team at Monobank", "QA Engineer at Checkout Team", "Monobank"),
        ("  Senior Mobile QA Engineer  ", "Senior Mobile QA Engineer", "Djinni Employer"),
    ],
)
def test_get_jobs_extracts_company_from_title_suffix(monkeypatch, raw_title, expected_title, expected_company):
    rss_bytes = _wrap_rss_item(raw_title)
    monkeypatch.setattr(djinni.requests, "get", Mock(return_value=_make_response(rss_bytes)))

    jobs = djinni.get_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == expected_title
    assert jobs[0]["company_name"] == expected_company


def test_get_jobs_strips_whitespace_from_rss_fields(monkeypatch):
    rss_bytes = _wrap_rss_item(
        title="  Manual QA at SoftServe  ",
        link="  https://djinni.co  ",
        pub_date="  Fri, 25 Dec 2026 09:00:00 +0200  ",
        description="  Remote role description  ",
    )
    monkeypatch.setattr(djinni.requests, "get", Mock(return_value=_make_response(rss_bytes)))

    job = djinni.get_jobs()[0]

    assert job["title"] == "Manual QA"
    assert job["company_name"] == "SoftServe"
    assert job["url"] == "https://djinni.co"
    assert job["date"] == "Fri, 25 Dec 2026 09:00:00 +0200"
    assert job["description"] == "Remote role description"


def test_get_jobs_defaults_missing_optional_fields_to_empty_strings(monkeypatch):
    minimal_rss = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>QA Engineer at MacPaw</title>
      <link>https://djinni.co</link>
    </item>
  </channel>
</rss>"""
    monkeypatch.setattr(djinni.requests, "get", Mock(return_value=_make_response(minimal_rss)))

    jobs = djinni.get_jobs()

    assert len(jobs) == 1
    assert jobs[0] == {
        "title": "QA Engineer",
        "company_name": "MacPaw",
        "location": "Ukraine / Remote",
        "url": "https://djinni.co",
        "date": "",
        "description": "",
        "source": "Djinni",
    }


def test_get_jobs_returns_empty_list_when_channel_has_no_items(monkeypatch):
    empty_rss = b'<?xml version="1.0" encoding="utf-8"?><rss><channel><title>Empty</title></channel></rss>'
    monkeypatch.setattr(djinni.requests, "get", Mock(return_value=_make_response(empty_rss)))

    assert djinni.get_jobs() == []


@pytest.mark.parametrize("status_code", [403, 500])
def test_get_jobs_raises_on_http_error(monkeypatch, status_code):
    monkeypatch.setattr(
        djinni.requests,
        "get",
        Mock(return_value=_make_response(b"Forbidden", status_code=status_code)),
    )

    with pytest.raises(requests.HTTPError):
        djinni.get_jobs()


def test_get_jobs_raises_on_malformed_xml(monkeypatch):
    monkeypatch.setattr(
        djinni.requests,
        "get",
        Mock(return_value=_make_response(b"<rss><channel><item><title>Unclosed")),
    )

    with pytest.raises(ET.ParseError):
        djinni.get_jobs()
