import json
import os
from datetime import datetime, timezone

HEALTH_FILE = os.path.join(os.path.dirname(__file__), "source_health.json")
ZERO_RUNS_THRESHOLD = 3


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


def evaluate_sources_health(run_results, health_data):
    """
    run_results: list of dicts [{"source": str, "count": int, "error": str | None}]
    Returns: (updated_health_data, alerts_list)
    """
    health = dict(health_data or {})
    alerts = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for res in run_results:
        source = res["source"]
        count = res["count"]
        error = res.get("error")

        prev = health.get(source, {})
        zero_streak = int(prev.get("consecutive_zero_runs", 0))

        if error:
            zero_streak += 1
            health[source] = {
                "consecutive_zero_runs": zero_streak,
                "last_error": str(error),
                "last_status": "error",
                "updated_at": now_iso,
            }
            alerts.append(f"❌ <b>{source}</b>: Exception — <code>{error}</code>")
        elif count == 0:
            zero_streak += 1
            health[source] = {
                "consecutive_zero_runs": zero_streak,
                "last_error": None,
                "last_status": "zero_jobs",
                "updated_at": now_iso,
            }
            if zero_streak >= ZERO_RUNS_THRESHOLD:
                alerts.append(
                    f"⚠️ <b>{source}</b>: 0 jobs for <b>{zero_streak}</b> consecutive runs"
                )
        else:
            # Source recovered or healthy -> reset counter
            health[source] = {
                "consecutive_zero_runs": 0,
                "last_error": None,
                "last_status": "ok",
                "last_job_count": count,
                "updated_at": now_iso,
            }

    return health, alerts
