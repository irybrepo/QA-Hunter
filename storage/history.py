import hashlib
import json
import os
import re
import time

HISTORY_FILE = "storage/sent_jobs.json"
TTL_SECONDS = 30 * 24 * 60 * 60  # 30 days


def generate_job_hash(company: str, title: str) -> str:
    """Create a 12-char SHA-256 hash from normalized company and job title."""
    clean_company = re.sub(r"\s+", " ", (company or "").strip().lower())
    clean_title = re.sub(r"\s+", " ", (title or "").strip().lower())
    raw_key = f"{clean_company}|{clean_title}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:12]


def load_sent_jobs() -> dict:
    """Load sent jobs history as {hash: timestamp}, migrating legacy list format and purging >30d records."""
    if not os.path.exists(HISTORY_FILE):
        return {}

    now = int(time.time())
    cutoff = now - TTL_SECONDS

    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}

    # Safe migration from legacy list of URLs to {key: timestamp}
    if isinstance(data, list):
        return {item: now for item in data if isinstance(item, str)}

    if isinstance(data, dict):
        return {
            k: int(ts)
            for k, ts in data.items()
            if isinstance(ts, (int, float)) and int(ts) >= cutoff
        }

    return {}


def save_sent_jobs(history: dict) -> None:
    """Purge expired records (>30 days) and save {hash: timestamp} to JSON."""
    now = int(time.time())
    cutoff = now - TTL_SECONDS

    cleaned = {
        k: int(ts)
        for k, ts in history.items()
        if isinstance(ts, (int, float)) and int(ts) >= cutoff
    }

    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, indent=2, sort_keys=True)
