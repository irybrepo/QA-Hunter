import json
import re
from datetime import datetime, timedelta, timezone
import pytest
from storage import health as health_mod
from storage.health import (
    ALERT_COOLDOWN_DAYS,
    ZERO_RUNS_THRESHOLD,
    evaluate_sources_health,
    load_source_health,
    mark_sources_alerted,
    save_source_health,
)

FIXED_NOW = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)
FIXED_NOW_ISO = "2026-12-25T10:00:00Z"

# --- Persistence: load_source_health & save_source_health ---

def test_load_source_health_returns_empty_dict_when_file_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(health_mod, "HEALTH_FILE", str(tmp_path / "missing_health.json"))
    assert load_source_health() == {}

@pytest.mark.parametrize(
    "raw_content",
    [
        "{broken json",
        "",
        "[]",
        '"plain string"',
        "123",
    ],
)
def test_load_source_health_handles_corrupted_or_non_dict_json(monkeypatch, tmp_path, raw_content):
    target = tmp_path / "source_health.json"
    target.write_text(raw_content, encoding="utf-8")
    monkeypatch.setattr(health_mod, "HEALTH_FILE", str(target))

    assert load_source_health() == {}

def test_save_and_load_source_health_round_trip(monkeypatch, tmp_path):
    target = tmp_path / "nested" / "source_health.json"
    monkeypatch.setattr(health_mod, "HEALTH_FILE", str(target))

    sample = {
        "Djinni": {
            "consecutive_zero_runs": 0,
            "last_error": None,
            "last_status": "ok",
            "last_job_count": 42,
            "last_alerted_at": None,
            "updated_at": FIXED_NOW_ISO,
        }
    }
    save_source_health(sample)

    assert target.exists()
    assert json.loads(target.read_text(encoding="utf-8")) == sample
    assert load_source_health() == sample

# --- Evaluation: errors & immediate alert conditions ---

def test_evaluate_sources_health_alerts_immediately_on_error():
    run_results = [{"source": "Djinni", "count": 0, "error": "HTTP 403 Forbidden"}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, {}, now=FIXED_NOW)

    assert alerted_sources == ["Djinni"]
    assert alerts == ["<b>Djinni</b>\n<code>HTTP 403 Forbidden</code>"]
    assert updated["Djinni"] == {
        "consecutive_zero_runs": 1,
        "last_error": "HTTP 403 Forbidden",
        "last_status": "error",
        "last_alerted_at": None,
        "updated_at": FIXED_NOW_ISO,
    }

def test_evaluate_sources_health_suppresses_error_alert_within_cooldown():
    recent_alert = (FIXED_NOW - timedelta(days=ALERT_COOLDOWN_DAYS - 1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    existing = {
        "Djinni": {
            "consecutive_zero_runs": 1,
            "last_error": "HTTP 403",
            "last_status": "error",
            "last_alerted_at": recent_alert,
        }
    }
    run_results = [{"source": "Djinni", "count": 0, "error": "HTTP 500"}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerts == []
    assert alerted_sources == []
    assert updated["Djinni"]["consecutive_zero_runs"] == 2
    assert updated["Djinni"]["last_error"] == "HTTP 500"
    assert updated["Djinni"]["last_alerted_at"] == recent_alert

def test_evaluate_sources_health_re_alerts_after_cooldown_expires():
    expired_alert = (FIXED_NOW - timedelta(days=ALERT_COOLDOWN_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    existing = {
        "Djinni": {
            "consecutive_zero_runs": 4,
            "last_error": "Timeout",
            "last_status": "error",
            "last_alerted_at": expired_alert,
        }
    }
    run_results = [{"source": "Djinni", "count": 0, "error": "Timeout again"}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerted_sources == ["Djinni"]
    assert alerts == ["<b>Djinni</b>\n<code>Timeout again</code>"]
    assert updated["Djinni"]["consecutive_zero_runs"] == 5

def test_evaluate_sources_health_alerts_when_last_alerted_at_timestamp_is_invalid():
    existing = {
        "DOU": {
            "consecutive_zero_runs": 1,
            "last_alerted_at": "invalid-timestamp",
        }
    }
    run_results = [{"source": "DOU", "count": 0, "error": "Parse failure"}]

    _, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerted_sources == ["DOU"]
    assert len(alerts) == 1

# --- Evaluation: consecutive zero runs threshold ---

@pytest.mark.parametrize("prior_streak", [0, 1])
def test_evaluate_sources_health_does_not_alert_below_zero_runs_threshold(prior_streak):
    existing = {"DOU": {"consecutive_zero_runs": prior_streak, "last_alerted_at": None}}
    run_results = [{"source": "DOU", "count": 0, "error": None}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerts == []
    assert alerted_sources == []
    assert updated["DOU"]["consecutive_zero_runs"] == prior_streak + 1
    assert updated["DOU"]["last_status"] == "zero_jobs"
    assert updated["DOU"]["last_error"] is None

def test_evaluate_sources_health_alerts_at_exact_zero_runs_threshold():
    existing = {"DOU": {"consecutive_zero_runs": ZERO_RUNS_THRESHOLD - 1, "last_alerted_at": None}}
    run_results = [{"source": "DOU", "count": 0, "error": None}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerted_sources == ["DOU"]
    assert alerts == [f"<b>DOU</b>\n0 jobs across {ZERO_RUNS_THRESHOLD} consecutive runs"]
    assert updated["DOU"]["consecutive_zero_runs"] == ZERO_RUNS_THRESHOLD

def test_evaluate_sources_health_suppresses_zero_runs_alert_during_cooldown():
    recent_alert = (FIXED_NOW - timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ")
    existing = {
        "DOU": {
            "consecutive_zero_runs": ZERO_RUNS_THRESHOLD,
            "last_alerted_at": recent_alert,
        }
    }
    run_results = [{"source": "DOU", "count": 0, "error": None}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerts == []
    assert alerted_sources == []
    assert updated["DOU"]["consecutive_zero_runs"] == ZERO_RUNS_THRESHOLD + 1

# --- Evaluation: recovery & naive datetime handling ---

def test_evaluate_sources_health_resets_streak_and_cooldown_on_recovery():
    existing = {
        "Djinni": {
            "consecutive_zero_runs": 5,
            "last_error": "HTTP 502",
            "last_status": "error",
            "last_alerted_at": "2026-12-20T10:00:00Z",
        }
    }
    run_results = [{"source": "Djinni", "count": 18, "error": None}]

    updated, alerts, alerted_sources = evaluate_sources_health(run_results, existing, now=FIXED_NOW)

    assert alerts == []
    assert alerted_sources == []
    assert updated["Djinni"] == {
        "consecutive_zero_runs": 0,
        "last_error": None,
        "last_status": "ok",
        "last_job_count": 18,
        "last_alerted_at": None,
        "updated_at": FIXED_NOW_ISO,
    }

def test_evaluate_sources_health_accepts_naive_now_datetime():
    naive_now = datetime(2026, 12, 25, 10, 0, 0)
    existing = {"RemoteOK": {"last_alerted_at": "2026-12-20T10:00:00Z"}}
    run_results = [{"source": "RemoteOK", "count": 0, "error": "Timeout"}]

    updated, alerts, _ = evaluate_sources_health(run_results, existing, now=naive_now)

    assert alerts == []
    assert updated["RemoteOK"]["updated_at"] == FIXED_NOW_ISO

# --- Marking alerted sources ---

def test_mark_sources_alerted_updates_only_specified_existing_sources():
    health_data = {
        "Djinni": {"last_alerted_at": None},
        "DOU": {"last_alerted_at": None},
    }

    result = mark_sources_alerted(
        health_data,
        ["Djinni", "UnknownSource"],
        alerted_at_iso=FIXED_NOW_ISO,
    )

    assert result["Djinni"]["last_alerted_at"] == FIXED_NOW_ISO
    assert result["DOU"]["last_alerted_at"] is None
    assert "UnknownSource" not in result

def test_mark_sources_alerted_uses_current_utc_iso_when_timestamp_omitted():
    health_data = {"Djinni": {"last_alerted_at": None}}

    result = mark_sources_alerted(health_data, ["Djinni"])

    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", result["Djinni"]["last_alerted_at"])

def test_mark_sources_alerted_returns_unchanged_when_empty():
    health_data = {"Djinni": {"last_alerted_at": None}}
    assert mark_sources_alerted(health_data, [], alerted_at_iso=FIXED_NOW_ISO) == health_data
