from unittest.mock import MagicMock, patch
import pytest
import requests

from sources import http_client


def _mock_response(status_code, payload=None, text="{}"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.url = "https://example.com"
    resp.text = text
    resp.json.return_value = payload if payload is not None else {}
    if status_code >= 400:
        err = requests.HTTPError(f"{status_code} Error")
        err.response = resp
        resp.raise_for_status.side_effect = err
    else:
        resp.raise_for_status.return_value = None
    return resp


def test_fetch_json_does_not_retry_on_404():
    mock_session = MagicMock()
    mock_session.get.return_value = _mock_response(404)

    with patch.object(http_client, "get_thread_session", return_value=mock_session), \
         patch("time.sleep") as mock_sleep:
        with pytest.raises(requests.HTTPError):
            http_client.fetch_json_with_retry("https://example.com", retries=2, use_cffi=False)

    assert mock_session.get.call_count == 1
    mock_sleep.assert_not_called()


def test_fetch_json_retries_exact_count_on_503():
    mock_session = MagicMock()
    mock_session.get.return_value = _mock_response(503)

    with patch.object(http_client, "get_thread_session", return_value=mock_session), \
         patch("time.sleep") as mock_sleep:
        with pytest.raises(requests.HTTPError):
            http_client.fetch_json_with_retry("https://example.com", retries=2, use_cffi=False)

    assert mock_session.get.call_count == 3
    assert mock_sleep.call_count == 2


def test_fetch_json_retries_on_network_error_and_recovers():
    mock_session = MagicMock()
    mock_session.get.side_effect = [
        requests.ConnectionError("reset by peer"),
        _mock_response(200, payload={"ok": True}, text='{"ok": true}'),
    ]

    with patch.object(http_client, "get_thread_session", return_value=mock_session), \
         patch("time.sleep") as mock_sleep:
        data = http_client.fetch_json_with_retry("https://example.com", retries=2, use_cffi=False)

    assert data == {"ok": True}
    assert mock_session.get.call_count == 2
    assert mock_sleep.call_count == 1
