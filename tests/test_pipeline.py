from datetime import datetime, timedelta, timezone
import pytest

import main
from storage import health, history

SOURCE_ALIASES = [
    "get_djinni_jobs",
    "get_dou_jobs",
    "get_lobbyx_jobs",
    "get_robotaua_jobs",
    "get_happymonday_jobs",
    "get_telegram_jobs",
    "get_justjoinit_jobs",
    "get_nofluffjobs_jobs",
    "get_devbg_jobs",
    "get_ashby_jobs",
    "get_greenhouse_jobs",
    "get_remotive_jobs",
    "get_remoteok_jobs",
    "get_jobicy_jobs",
    "get_arbeitnow_jobs",
    "get_himalayas_jobs",
    "get_weworkremotely_jobs",
    "get_workingnomads_jobs",
]


def _iso_days_ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")


def _make_job(source, job_id, title="Senior Manual QA Engineer", days_ago=1):
    slug = source.lower().replace(" ", "-")
    return {
        "source": source,
        "title": title,
        "company_name": "TestCorp",
        "location": "Remote",
        "url": f"https://example.com/{slug}/{job_id}",
        "date": _iso_days_ago(days_ago),
        "is_priority": True,
    }


def _mock_all_sources(monkeypatch, responses=None, failing_alias=None):
    responses = responses or {}
    for alias in SOURCE_ALIASES:
        if alias == failing_alias:
            def _fail():
                raise RuntimeError("Simulated source timeout")

            monkeypatch.setattr(main, alias, _fail)
        else:
            jobs = list(responses.get(alias, []))
            monkeypatch.setattr(main, alias, lambda j=jobs: list(j))


@pytest.fixture
def isolated_storage(monkeypatch, tmp_path):
    sent_file = tmp_path / "sent_jobs.json"
    health_file = tmp_path / "source_health.json"

    initial_sent = '{"https://example.com": "2026-12-20T00:00:00Z"}'
    initial_health = '{"Djinni": {"consecutive_zero_runs": 0, "last_alerted_at": null}}'

    sent_file.write_text(initial_sent, encoding="utf-8")
    health_file.write_text(initial_health, encoding="utf-8")

    monkeypatch.setattr(history, "HISTORY_FILE", str(sent_file))
    monkeypatch.setattr(health, "HEALTH_FILE", str(health_file))

    return {
        "sent_file": sent_file,
        "health_file": health_file,
        "initial_sent": initial_sent,
        "initial_health": initial_health,
    }


def test_source_list_matches_main():
    actual = {n for n in vars(main) if n.startswith("get_") and n.endswith("_jobs")}
    assert set(SOURCE_ALIASES) == actual


def test_pipeline_dry_run_smoke_all_18_sources(monkeypatch, isolated_storage, capsys):
    responses = {
        "get_djinni_jobs": [
            _make_job("Djinni", "101", "Middle Manual QA", days_ago=1),
            _make_job("Djinni", "101", "Middle Manual QA", days_ago=1),
        ],
        "get_happymonday_jobs": [
            _make_job("Happy Monday", "202", "Mobile QA Engineer", days_ago=2),
        ],
        "get_remoteok_jobs": [
            _make_job("RemoteOK", "303", "Frontend Developer", days_ago=1),
        ],
        "get_dou_jobs": [
            _make_job("DOU", "404", "Manual QA Engineer", days_ago=20),
        ],
    }
    _mock_all_sources(monkeypatch, responses=responses)

    telegram_calls = []
    monkeypatch.setattr(main, "notify_new_jobs", lambda *a, **kw: telegram_calls.append(("jobs", a)))
    monkeypatch.setattr(main, "notify_health_alerts", lambda *a, **kw: telegram_calls.append(("health", a)))
    monkeypatch.setattr(main.sys, "argv", ["main.py", "--dry-run"])

    main.main()

    out = capsys.readouterr().out
    assert out.count("[OK] ") == 18
    assert "Total unique jobs fetched: 4" in out
    assert "Relevant Manual QA jobs (<= 14 days, UA-friendly): 2" in out
    assert "[DRY-RUN] Skipping Telegram notification and history/health save." in out
    assert "[Happy Monday] Mobile QA Engineer @ TestCorp" in out

    assert telegram_calls == []
    assert isolated_storage["sent_file"].read_text(encoding="utf-8") == isolated_storage["initial_sent"]
    assert isolated_storage["health_file"].read_text(encoding="utf-8") == isolated_storage["initial_health"]


def test_pipeline_dry_run_continues_when_one_source_fails(monkeypatch, isolated_storage, capsys):
    responses = {
        "get_dou_jobs": [
            _make_job("DOU", "501", "Manual QA Engineer", days_ago=1),
        ],
    }
    _mock_all_sources(
        monkeypatch,
        responses=responses,
        failing_alias="get_robotaua_jobs",
    )

    telegram_calls = []
    monkeypatch.setattr(main, "notify_new_jobs", lambda *a, **kw: telegram_calls.append(("jobs", a)))
    monkeypatch.setattr(main, "notify_health_alerts", lambda *a, **kw: telegram_calls.append(("health", a)))
    monkeypatch.setattr(main.sys, "argv", ["main.py", "--dry-run"])

    main.main()

    out = capsys.readouterr().out
    assert "[ERROR] Robota.ua: Simulated source timeout" in out
    assert out.count("[OK] ") == 17
    assert "Relevant Manual QA jobs (<= 14 days, UA-friendly): 1" in out
    assert "[DRY-RUN] Health alerts that would be sent:" in out
    assert "Robota.ua" in out
    assert "[DRY-RUN] Skipping Telegram notification and history/health save." in out

    assert telegram_calls == []
    assert isolated_storage["sent_file"].read_text(encoding="utf-8") == isolated_storage["initial_sent"]
    assert isolated_storage["health_file"].read_text(encoding="utf-8") == isolated_storage["initial_health"]
