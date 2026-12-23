from unittest.mock import patch, MagicMock
import pytest
import requests
from sources.remoteok import get_jobs


@patch("sources.remoteok.requests.get")
def test_get_jobs_normalizes_data_correctly(mock_get):
    mock_response = MagicMock()
    mock_response.json.return_value = [
        {"legal": "RemoteOK API metadata"},
        {
            "position": "Senior QA Engineer",
            "company": "TestCorp",
            "location": "",  # Проверяем fallback на "Worldwide"
            "url": "https://remoteok.com",
            "date": "2026-12-04T10:00:00+00:00",
            "description": "Manual and automated testing"
        }
    ]
    mock_get.return_value = mock_response

    jobs = get_jobs()

    assert len(jobs) == 1
    assert jobs[0] == {
        "title": "Senior QA Engineer",
        "company_name": "TestCorp",
        "location": "Worldwide",
        "url": "https://remoteok.com",
        "date": "2026-12-04T10:00:00+00:00",
        "description": "Manual and automated testing",
        "source": "RemoteOK"
    }


@patch("sources.remoteok.requests.get")
def test_get_jobs_raises_on_http_error(mock_get):
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = requests.HTTPError("503 Server Error")
    mock_get.return_value = mock_response

    with pytest.raises(requests.HTTPError):
        get_jobs()
