from unittest.mock import patch, MagicMock
from sources.remoteok import get_jobs


@patch("sources.remoteok.requests.get")
def test_get_jobs_parses_response_correctly(mock_get):
    # Подготавливаем фейковый ответ от API RemoteOK (первый элемент у них обычно метаданные)
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = [
        {"legal": "RemoteOK API metadata"},
        {
            "position": "Senior QA Engineer",
            "company": "TestCorp",
            "url": "https://remoteok.com",
            "date": "2026-12-04T10:00:00+00:00",
            "tags": ["qa", "testing"]
        }
    ]
    mock_get.return_value = mock_response

    jobs = get_jobs()

    # Проверяем результат через assert
    assert isinstance(jobs, list)
    assert len(jobs) > 0
    assert "Senior QA Engineer" in str(jobs[0])
