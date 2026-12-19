import json
import os
from datetime import datetime, timedelta, timezone

HEALTH_FILE = os.path.join(os.path.dirname(__file__), "source_health.json")
ZERO_RUNS_THRESHOLD = 3
ALERT_COOLDOWN_DAYS = 7


def load_source_health():
    if not os.path.exists(HEALTH_FILE):
        return {}
    try:
        with open(HEALTH_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as e:
        print(f"[WARN] Failed to load {HEALTH_FILE}: {e}")
        return {}


def save_source_health(health_data):
    os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
    with open(HEALTH_FILE, "w", encoding="utf-8") as f:
        json.dump(health_data, f, indent=2, ensure_ascii=False)


def _should_send_alert(last_alerted_at, now_dt):
    if not last_alerted_at:
        return True
    try:
        last_dt = datetime.strptime(last_alerted_at, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
        return (now_dt - last_dt) >= timedelta(days=ALERT_COOLDOWN_DAYS)
    except ValueError:
        return True


def mark_sources_alerted(health_data, alerted_sources, alerted_at_iso=None):
    if not alerted_sources:
        return health_data

    timestamp = alerted_at_iso or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for source in alerted_sources:
        if source in health_data:
            health_data[source]["last_alerted_at"] = timestamp
    return health_data


def evaluate_sources_health(run_results, health_data, now=None):
    """
    run_results: list of dicts [{"source": str, "count": int, "error": str | None}]
    Returns: (updated_health_data, alerts_list, alerted_sources)
    """
    health = dict(health_data or {})
    alerts = []
    alerted_sources = []

    now_dt = now or datetime.now(timezone.utc)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    for res in run_results:
        source = res["source"]
        count = res["count"]
        error = res.get("error")

        prev = health.get(source, {})
        zero_streak = int(prev.get("consecutive_zero_runs", 0))
        last_alerted_at = prev.get("last_alerted_at")

        if error:
            zero_streak += 1
            health[source] = {
                "consecutive_zero_runs": zero_streak,
                "last_error": str(error),
                "last_status": "error",
                "last_alerted_at": last_alerted_at,
                "updated_at": now_iso,
            }
            if _should_send_alert(last_alerted_at, now_dt):
                alerts.append(f"<b>{source}</b>\n<code>{error}</code>")
                alerted_sources.append(source)
        elif count == 0:
            zero_streak += 1
            health[source] = {
                "consecutive_zero_runs": zero_streak,
                "last_error": None,
                "last_status": "zero_jobs",
                "last_alerted_at": last_alerted_at,
                "updated_at": now_iso,
            }
            if zero_streak >= ZERO_RUNS_THRESHOLD and _should_send_alert(last_alerted_at, now_dt):
                alerts.append(
                    f"<b>{source}</b>\n0 jobs across {zero_streak} consecutive runs"
                )
                alerted_sources.append(source)
        else:
            # Source recovered or healthy -> reset counter and cooldown
            health[source] = {
                "consecutive_zero_runs": 0,
                "last_error": None,
                "last_status": "ok",
                "last_job_count": count,
                "last_alerted_at": None,
                "updated_at": now_iso,
            }

    return health, alerts, alerted_sources
