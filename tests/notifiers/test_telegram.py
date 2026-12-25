from unittest.mock import MagicMock, patch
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

def test_clean_token_strips_whitespace_and_extracts_valid_format():
    assert _clean_token("  123456:ABC-def_789 \n") == "123456:ABC-def_789"
    assert _clean_token("bot123456:ABC-def_789") == "123456:ABC-def_789"
    assert _clean_token("") == ""
    assert _clean_token(None) == ""


# --- Message formatting ---

def test_format_job_message_ua_source_with_priority():
    job = {
        "source": "Djinni",
        "title": "Middle Mobile QA Engineer",
        "company_name": "MacPaw",
        "url": "https://djinni.co",
        "location": "Ukraine / Remote",
        "is_priority": True,
        "days_old": 2,
    }
    msg = format_job_message(job)

    assert "🇺🇦 <b>UA REMOTE</b> | 🔥 <b>Middle Mobile QA Engineer</b>" in msg
    assert "🏢 MacPaw" in msg
    assert "📍 Ukraine / Remote • 🕒 2d ago • 📌 Djinni" in msg
    assert "🔗 https://djinni.co" in msg


def test_format_job_message_global_source_without_age_and_with_html_escape():
    job = {
        "source": "RemoteOK",
        "title": "QA <Manual & Mobile>",
        "company_name": "AT&T <Labs>",
        "url": "https://remoteok.com",
        "is_priority": False,
        "days_old": 99,
    }
    msg = format_job_message(job)

    assert "🌍 <b>GLOBAL REMOTE</b> | <b>QA &lt;Manual &amp; Mobile&gt;</b>" in msg
    assert "🏢 AT&amp;T &lt;Labs&gt;" in msg
    assert "🗺 Worldwide / Remote • 📌 RemoteOK" in msg
    assert "99d ago" not in msg
    assert "🔗 https://remoteok.com" in msg


# --- Delivery & deduplication ---

@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_skips_duplicates_and_updates_history(mock_post, mock_sleep):
    mock_post.return_value = _make_response(200)

    already_sent_hash_job = {
        "source": "Djinni",
        "title": "QA Engineer",
        "company_name": "OldHashCo",
        "url": "https://example.com",
    }
    already_sent_url_job = {
        "source": "DOU",
        "title": "Manual QA",
        "company_name": "LegacyUrlCo",
        "url": "https://example.com",
    }
    new_job = {
        "source": "RemoteOK",
        "title": "Mobile QA",
        "company_name": "FreshCo",
        "url": "https://fresh-job.test",
    }
    duplicate_in_batch = {
        "source": "Himalayas",
        "title": "Mobile QA",
        "company_name": "FreshCo",
        "url": "https://fresh-job.test",
    }
    no_url_job = {
        "source": "Jobicy",
        "title": "QA Lead",
        "company_name": "NoUrlCo",
        "url": "",
    }

    existing_hash = generate_job_hash("OldHashCo", "QA Engineer")
    initial_history = {
        existing_hash: 1700000000,
        "https://example.com": 1700000001,
    }

    updated_history = notify_new_jobs(
        [
            already_sent_hash_job,
            already_sent_url_job,
            new_job,
            duplicate_in_batch,
            no_url_job,
        ],
        bot_token="123456:TEST_TOKEN",
        chat_id="-100123456",
        sent_history=initial_history,
    )

    assert mock_post.call_count == 1
    call_args, call_kwargs = mock_post.call_args
    assert call_args[0].endswith("/bot123456:TEST_TOKEN/sendMessage")
    assert call_kwargs["json"]["chat_id"] == "-100123456"
    assert call_kwargs["json"]["parse_mode"] == "HTML"
    assert "FreshCo" in call_kwargs["json"]["text"]

    new_hash = generate_job_hash("FreshCo", "Mobile QA")
    assert new_hash in updated_history
    assert existing_hash in updated_history
    assert "https://example.com" in updated_history
    mock_sleep.assert_called_once_with(1.5)


@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_missing_credentials_skips_sending(mock_post):
    jobs = [
        {
            "source": "Djinni",
            "title": "QA Engineer",
            "company_name": "TestCo",
            "url": "https://example.com",
        }
    ]
    initial_history = {"abc123456789": 1700000000}

    result_no_token = notify_new_jobs(jobs, "", "-100123", initial_history)
    result_no_chat = notify_new_jobs(jobs, "123:TOKEN", "   ", initial_history)

    assert mock_post.call_count == 0
    assert result_no_token == initial_history
    assert result_no_chat == initial_history


# --- Error handling ---

@patch("notifiers.telegram.time.sleep")
@patch("notifiers.telegram.requests.post")
def test_notify_new_jobs_handles_api_and_network_errors(mock_post, mock_sleep):
    mock_post.side_effect = [
        _make_response(429, '{"ok": false, "description": "Too Many Requests"}'),
        requests.exceptions.Timeout("Connection timed out"),
        _make_response(200),
    ]

    jobs = [
        {"source": "Djinni", "title": "QA 1", "company_name": "Co 1", "url": "https://example.com"},
        {"source": "Djinni", "title": "QA 2", "company_name": "Co 2", "url": "https://example.com"},
        {"source": "Djinni", "title": "QA 3", "company_name": "Co 3", "url": "https://example.com"},
    ]

    updated_history = notify_new_jobs(
        jobs,
        bot_token="123456:TEST_TOKEN",
        chat_id="-100123456",
        sent_history={},
    )

    assert mock_post.call_count == 3
    assert generate_job_hash("Co 1", "QA 1") not in updated_history
    assert generate_job_hash("Co 2", "QA 2") not in updated_history
    assert generate_job_hash("Co 3", "QA 3") in updated_history


# --- Health alerts ---

@patch("notifiers.telegram.requests.post")
def test_notify_health_alerts_success_failure_and_empty_cases(mock_post):
    # Empty alerts -> no request
    assert notify_health_alerts([], "123:TOKEN", "-100999") is False
    assert mock_post.call_count == 0

    # Missing credentials -> no request
    assert notify_health_alerts(["Djinni: 0 jobs"], "", "-100999") is False
    assert notify_health_alerts(["Djinni: 0 jobs"], "123:TOKEN", "") is False
    assert mock_post.call_count == 0

    # Valid alert -> sends formatted message
    mock_post.return_value = _make_response(200)
    alerts = ["Djinni: HTTP 403 Forbidden", "DOU: 3 consecutive empty runs"]
    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is True
    assert mock_post.call_count == 1
    payload = mock_post.call_args[1]["json"]
    assert payload["chat_id"] == "-100999"
    assert "QA-Hunter Scraper Health Alert" in payload["text"]
    assert "Djinni: HTTP 403 Forbidden" in payload["text"]
    assert "DOU: 3 consecutive empty runs" in payload["text"]

    # API error (500) -> returns False
    mock_post.return_value = _make_response(500, '{"ok": false, "description": "Internal Error"}')
    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is False

    # Network exception -> returns False without crashing
    mock_post.side_effect = requests.exceptions.RequestException("Network unreachable")
    assert notify_health_alerts(alerts, "123:TOKEN", "-100999") is False
