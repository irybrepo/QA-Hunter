import json
import pytest
import storage.history as history_module
from storage.history import (
    TTL_SECONDS,
    generate_job_hash,
    load_sent_jobs,
    save_sent_jobs,
)

FIXED_NOW = 1_700_000_000


@pytest.fixture
def isolated_history_file(tmp_path, monkeypatch):
    file_path = tmp_path / "nested_storage" / "sent_jobs.json"
    monkeypatch.setattr(history_module, "HISTORY_FILE", str(file_path))
    monkeypatch.setattr(history_module.time, "time", lambda: FIXED_NOW)
    return file_path


def test_generate_job_hash_is_stable():
    assert generate_job_hash("Acme Corp", "Manual QA Engineer") == "993658d2aae9"


def test_generate_job_hash_differs_for_different_jobs():
    base = generate_job_hash("Acme", "QA")

    assert base != generate_job_hash("Other", "QA")
    assert base != generate_job_hash("Acme", "SDET")


def test_generate_job_hash_normalizes_case_and_whitespace():
    hash_clean = generate_job_hash("Acme Corp", "Manual QA Engineer")
    hash_messy = generate_job_hash("  ACME   corp\n", "\tManual   QA\nEngineer  ")

    assert hash_clean == hash_messy
    assert len(hash_clean) == 12


def test_generate_job_hash_handles_none_and_empty_strings():
    hash_none = generate_job_hash(None, None)
    hash_empty = generate_job_hash("", "   ")

    assert hash_none == hash_empty
    assert len(hash_none) == 12


def test_load_sent_jobs_returns_empty_dict_when_file_missing(isolated_history_file):
    result = load_sent_jobs()

    assert result == {}


def test_load_sent_jobs_purges_expired_and_keeps_valid_records(isolated_history_file):
    isolated_history_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fresh_job": FIXED_NOW - 100,
        "exact_boundary_job": FIXED_NOW - TTL_SECONDS,
        "expired_by_one_sec": FIXED_NOW - TTL_SECONDS - 1,
        "very_old_job": FIXED_NOW - (60 * 24 * 60 * 60),
    }
    isolated_history_file.write_text(json.dumps(payload), encoding="utf-8")

    result = load_sent_jobs()

    assert result == {
        "fresh_job": FIXED_NOW - 100,
        "exact_boundary_job": FIXED_NOW - TTL_SECONDS,
    }


def test_load_sent_jobs_migrates_legacy_list_format(isolated_history_file):
    isolated_history_file.parent.mkdir(parents=True, exist_ok=True)
    legacy_payload = [
        "https://djinni.co",
        "https://dou.ua",
        12345,
        None,
    ]
    isolated_history_file.write_text(json.dumps(legacy_payload), encoding="utf-8")

    result = load_sent_jobs()

    assert result == {
        "https://djinni.co": FIXED_NOW,
        "https://dou.ua": FIXED_NOW,
    }


@pytest.mark.parametrize(
    "raw_content",
    [
        "{corrupted json: [",
        "",
        '"just a plain string"',
        "42",
    ],
)
def test_load_sent_jobs_handles_corrupted_or_unexpected_json(isolated_history_file, raw_content):
    isolated_history_file.parent.mkdir(parents=True, exist_ok=True)
    isolated_history_file.write_text(raw_content, encoding="utf-8")

    result = load_sent_jobs()

    assert result == {}


def test_load_sent_jobs_ignores_invalid_timestamp_values(isolated_history_file):
    isolated_history_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "valid_float_ts": FIXED_NOW - 10.9,
        "invalid_str_ts": "not-a-timestamp",
        "invalid_none_ts": None,
    }
    isolated_history_file.write_text(json.dumps(payload), encoding="utf-8")

    result = load_sent_jobs()

    assert result == {"valid_float_ts": FIXED_NOW - 11}


def test_save_sent_jobs_creates_directory_sorts_keys_and_purges_expired(isolated_history_file):
    history_to_save = {
        "b_valid": FIXED_NOW - 500,
        "a_boundary": FIXED_NOW - TTL_SECONDS,
        "c_expired": FIXED_NOW - TTL_SECONDS - 1,
        "d_invalid": "bad_value",
    }

    save_sent_jobs(history_to_save)

    assert isolated_history_file.exists()
    saved_data = json.loads(isolated_history_file.read_text(encoding="utf-8"))
    assert saved_data == {
        "a_boundary": FIXED_NOW - TTL_SECONDS,
        "b_valid": FIXED_NOW - 500,
    }
    assert list(saved_data.keys()) == ["a_boundary", "b_valid"]


def test_save_and_load_sent_jobs_round_trip(isolated_history_file):
    initial_history = {
        "job_alpha": FIXED_NOW - 120,
        "job_beta": FIXED_NOW - 3600,
    }

    save_sent_jobs(initial_history)
    reloaded_history = load_sent_jobs()

    assert reloaded_history == initial_history
