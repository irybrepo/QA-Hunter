from unittest.mock import MagicMock, patch
import pytest
import requests
from notifiers.telegram import (
    _clean_token,
    format_job_message,
    notify_health_alerts,
    notify_new_jobs,
)
from storage.history import generate_job_hash


def _make_response(status_code=200, text='{"ok": true}'):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.text = text
    return mock_resp


# --- Token cleaning ---

@pytest.mark.parametrize(
    "raw_token,expected",
    [
        ("  123456:ABC-def_789 \n", "123456:ABC-def_789"),
        ("bot123456:ABC-def_789", "123456:ABC-def_789"),
        ("", ""),
        (None, ""),
    ],
)
def test_clean_token_sanitizes_input(raw_token, expected):
    assert _clean_token(raw_token) == expected


# --- Message formatting ---

def test_format_job_message_ua_source_with_priority():
    job = {
        "source": "Djinni",
        "title": "Middle Mobile QA Engineer",
        "company_name": "MacPaw",
        "url": "https://djinni.test",
        "location": "Ukraine / Remote",
        "is_priority": True,
        "days_old": 2,
    }
    msg = format_job_message(job)

    assert "🇺🇦 <b>UA REMOTE</b> | 🔥 <b>Middle Mobile QA Engineer</b>" in msg
    assert "🏢 MacPaw" in msg
    assert "📍 Ukraine / Remote • 🕒 2d ago • 📌 Djinni" in msg
    assert "🔗 https://djinni.test" in msg


def test_format_job_message_global_source_escapes_all_html_fields():
    job = {
        "source": "RemoteOK",
        "title": "QA <Manual & Mobile>",
        "company_name": "AT&T <Labs>",
        "location": "EU <Remote & Async>",
        "url": "https://remoteok.test",
        "is_priority": False,
        "days_old": 99,
    }
    msg = format_job_message(job)

    assert "🌍 <b>GLOBAL REMOTE</b> | <b>QA &lt;Manual &amp; Mobile&gt;</b>" in msg
    assert "🏢 AT&amp;T &lt;Labs&gt;" in msg
    assert "🗺 EU &lt;Remote &amp; Async&gt; • 📌 RemoteOK" in msg
    assert "99d ago" not in msg
    assert "🔗 https://remoteok.test" in msg


# --- Delivery & deduplication ---

@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_skips_already_sent_by_hash(mock_post, mock_sleep):
    mock_post.return_value = _make_response(200)

    already_sent_hash_job = {
        "source": "Djinni",
        "title": "QA Engineer",
        "company_name": "OldHashCo",
        "url": "https://hash-only.test",
    }
    existing_hash = generate_job_hash("OldHashCo", "QA Engineer")
    initial_history = {existing_hash: 1700000000}

    updated_history = notify_new_jobs(
        [already_sent_hash_job],
        bot_token="123456:TEST_TOKEN",
        chat_id="-100123456",
        sent_history=initial_history,
    )

    assert mock_post.call_count == 0
    assert mock_sleep.call_count == 0
    assert updated_history == initial_history


@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_skips_already_sent_by_legacy_url(mock_post, mock_sleep):
    mock_post.return_value = _make_response(200)

    already_sent_url_job = {
        "source": "DOU",
        "title": "Manual QA",
        "company_name": "LegacyUrlCo",
        "url": "https://legacy-url.test",
    }
    initial_history = {"https://legacy-url.test": 1700000001}

    updated_history = notify_new_jobs(
        [already_sent_url_job],
        bot_token="123456:TEST_TOKEN",
        chat_id="-100123456",
        sent_history=initial_history,
    )

    assert mock_post.call_count == 0
    assert mock_sleep.call_count == 0
    assert updated_history == initial_history


@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_sends_new_job_and_skips_batch_duplicate_and_empty_url(mock_post, mock_sleep):
    mock_post.return_value = _make_response(200)

    new_job = {
        "source": "RemoteOK",
        "title": "Mobile QA",
        "company_name": "FreshCo",
        "url": "https://fresh-1.test",
    }
    duplicate_in_batch = {
        "source": "Himalayas",
        "title": "Mobile QA",
        "company_name": "FreshCo",
        "url": "https://fresh-dup.test",
    }
    no_url_job = {
        "source": "Jobicy",
        "title": "QA Lead",
        "company_name": "NoUrlCo",
        "url": "",
    }

    updated_history = notify_new_jobs(
        [new_job, duplicate_in_batch, no_url_job],
        bot_token="123456:TEST_TOKEN",
        chat_id="-100123456",
        sent_history={},
    )

    assert mock_post.call_count == 1
    call_args, call_kwargs = mock_post.call_args
    assert call_args[0].endswith("/bot123456:TEST_TOKEN/sendMessage")
    assert call_kwargs["json"]["chat_id"] == "-100123456"
    assert call_kwargs["json"]["parse_mode"] == "HTML"
    assert "FreshCo" in call_kwargs["json"]["text"]

    new_hash = generate_job_hash("FreshCo", "Mobile QA")
    assert new_hash in updated_history
    assert len(updated_history) == 1
    mock_sleep.assert_called_once_with(1.5)


@pytest.mark.parametrize(
    "bot_token,chat_id",
    [
        ("", "-100123"),
        ("123:TOKEN", "   "),
    ],
)
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_missing_credentials_skips_sending(mock_post, bot_token, chat_id):
    jobs = [
        {
            "source": "Djinni",
            "title": "QA Engineer",
            "company_name": "TestCo",
            "url": "https://valid-job.test",
        }
    ]
    initial_history = {"abc123456789": 1700000000}

    result = notify_new_jobs(jobs, bot_token, chat_id, initial_history)

    assert mock_post.call_count == 0
    assert result == initial_history


# --- Error handling ---

@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_does_not_record_history_on_api_429_error(mock_post, mock_sleep):
    mock_post.return_value = _make_response(429, '{"ok": false, "description": "Too Many Requests"}')
    jobs = [{"source": "Djinni", "title": "QA 1", "company_name": "Co 1", "url": "https://err-429.test"}]

    updated_history = notify_new_jobs(jobs, "123456:TEST_TOKEN", "-100123456", {})

    assert mock_post.call_count == 1
    assert mock_sleep.call_count == 1
    assert generate_job_hash("Co 1", "QA 1") not in updated_history


@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_does_not_record_history_on_network_timeout(mock_post, mock_sleep):
    mock_post.side_effect = requests.exceptions.Timeout("Connection timed out")
    jobs = [{"source": "Djinni", "title": "QA 2", "company_name": "Co 2", "url": "https://err-timeout.test"}]

    updated_history = notify_new_jobs(jobs, "123456:TEST_TOKEN", "-100123456", {})

    assert mock_post.call_count == 1
    assert mock_sleep.call_count == 1
    assert generate_job_hash("Co 2", "QA 2") not in updated_history


# --- Health alerts ---

@pytest.mark.parametrize(
    "alerts,bot_token,chat_id",
    [
        ([], "123:TOKEN", "-100999"),
        (["Djinni: 0 jobs"], "", "-100999"),
        (["Djinni: 0 jobs"], "123:TOKEN", ""),
    ],
)
@patch("notifiers.telegram.requests.post")
def test_notify_health_alerts_skips_when_empty_or_missing_credentials(mock_post, alerts, bot_token, chat_id):
    assert notify_health_alerts(alerts, bot_token, chat_id) is False
    assert mock_post.call_count == 0


@patch("notifiers.telegram.requests.post")
def test_notify_health_alerts_sends_formatted_message_on_success(mock_post):
    mock_post.return_value = _make_response(200)
    alerts = ["Djinni: HTTP 403 Forbidden", "DOU: 3 consecutive empty runs"]

    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is True
    assert mock_post.call_count == 1
    payload = mock_post.call_args[1]["json"]
    assert payload["chat_id"] == "-100999"
    assert "QA-Hunter Scraper Health Alert" in payload["text"]
    assert "Djinni: HTTP 403 Forbidden" in payload["text"]
    assert "DOU: 3 consecutive empty runs" in payload["text"]


@patch("notifiers.telegram.requests.post")
def test_notify_health_alerts_returns_false_on_api_or_network_failure(mock_post):
    alerts = ["Djinni: HTTP 403 Forbidden"]

    mock_post.return_value = _make_response(500, '{"ok": false, "description": "Internal Error"}')
    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is False

    mock_post.side_effect = requests.exceptions.RequestException("Network unreachable")
    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is False
