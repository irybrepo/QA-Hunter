from concurrent.futures import ThreadPoolExecutor, as_completed
import html
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

from config import MAX_WORKERS
from sources.djinni import get_jobs as get_djinni_jobs
from sources.dou import get_jobs as get_dou_jobs
from sources.lobbyx import get_jobs as get_lobbyx_jobs
from sources.robotaua import get_jobs as get_robotaua_jobs
from sources.happymonday import get_jobs as get_happymonday_jobs
from sources.telegram_jobs import get_jobs as get_telegram_jobs
from sources.justjoinit import get_jobs as get_justjoinit_jobs
from sources.nofluffjobs import get_jobs as get_nofluffjobs_jobs
from sources.devbg import get_jobs as get_devbg_jobs
from sources.ashby import get_jobs as get_ashby_jobs
from sources.greenhouse import get_jobs as get_greenhouse_jobs
from sources.remotive import get_jobs as get_remotive_jobs
from sources.remoteok import get_jobs as get_remoteok_jobs
from sources.jobicy import get_jobs as get_jobicy_jobs
from sources.arbeitnow import get_jobs as get_arbeitnow_jobs
from sources.himalayas import get_jobs as get_himalayas_jobs
from sources.weworkremotely import get_jobs as get_weworkremotely_jobs
from sources.workingnomads import get_jobs as get_workingnomads_jobs

from filters.qa_filter import filter_qa_jobs
from filters.deduplicate import remove_duplicates
from storage.history import load_sent_jobs, save_sent_jobs
from storage.health import (
    load_source_health,
    save_source_health,
    evaluate_sources_health,
    mark_sources_alerted,
)
from notifiers.telegram import notify_new_jobs, notify_health_alerts


def fetch_safely(source_name, fetch_func):
    start_time = time.perf_counter()
    try:
        jobs = fetch_func()
        elapsed = time.perf_counter() - start_time
        print(f"[OK] {source_name}: {len(jobs)} jobs ({elapsed:.2f}s)")
        return jobs, {"source": source_name, "count": len(jobs), "error": None}
    except Exception as e:
        elapsed = time.perf_counter() - start_time
        print(f"[ERROR] {source_name}: {e} ({elapsed:.2f}s)")
        safe_err = html.escape(str(e)[:200])
        return [], {"source": source_name, "count": 0, "error": safe_err}


def main():
    dry_run = "--dry-run" in sys.argv
    pipeline_start = time.perf_counter()

    sources = [
        ("Djinni", get_djinni_jobs),
        ("DOU", get_dou_jobs),
        ("Lobby X", get_lobbyx_jobs),
        ("Robota.ua", get_robotaua_jobs),
        ("Happy Monday", get_happymonday_jobs),
        ("Telegram", get_telegram_jobs),
        ("Just Join IT", get_justjoinit_jobs),
        ("No Fluff Jobs", get_nofluffjobs_jobs),
        ("DEV.BG", get_devbg_jobs),
        ("AshbyHQ", get_ashby_jobs),
        ("Greenhouse", get_greenhouse_jobs),
        ("Remotive", get_remotive_jobs),
        ("RemoteOK", get_remoteok_jobs),
        ("Jobicy", get_jobicy_jobs),
        ("Arbeitnow", get_arbeitnow_jobs),
        ("Himalayas", get_himalayas_jobs),
        ("We Work Remotely", get_weworkremotely_jobs),
        ("Working Nomads", get_workingnomads_jobs),
    ]

    results_by_index = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_idx = {
            executor.submit(fetch_safely, name, func): idx
            for idx, (name, func) in enumerate(sources)
        }
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            results_by_index[idx] = future.result()

    all_jobs = []
    run_results = []
    for idx in range(len(sources)):
        jobs, status = results_by_index[idx]
        all_jobs.extend(jobs)
        run_results.append(status)

    unique_jobs = remove_duplicates(all_jobs)
    qa_jobs = filter_qa_jobs(unique_jobs)

    total_elapsed = time.perf_counter() - pipeline_start
    print("-" * 60)
    print(f"Total unique jobs fetched: {len(unique_jobs)}")
    print(f"Relevant Manual QA jobs (<= 14 days, UA-friendly): {len(qa_jobs)}")
    print(f"Total scraping time: {total_elapsed:.2f}s")

    health_data = load_source_health()
    updated_health, health_alerts, alerted_sources = evaluate_sources_health(
        run_results, health_data
    )

    if dry_run:
        print("[DRY-RUN] Skipping Telegram notification and history/health save.")
        if health_alerts:
            print("[DRY-RUN] Health alerts that would be sent:")
            for alert in health_alerts:
                print(f"  -> {alert}")
        for job in qa_jobs:
            if job.get("source") == "Happy Monday":
                print(
                    f"  -> [Happy Monday] {job.get('title')} @ {job.get('company_name')} "
                    f"({job.get('location')}) | {job.get('url')}"
                )
        return

    bot_token = os.getenv("TG_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TG_CHAT_ID", "").strip()
    admin_chat_id = (
        os.getenv("ADMIN_CHAT_ID", "").strip()
        or os.getenv("TELEGRAM_CHAT_ID", "").strip()
        or chat_id
    )

    sent_history = load_sent_jobs()
    updated_history = notify_new_jobs(qa_jobs, bot_token, chat_id, sent_history)
    save_sent_jobs(updated_history)

    if notify_health_alerts(health_alerts, bot_token, admin_chat_id):
        updated_health = mark_sources_alerted(updated_health, alerted_sources)

    save_source_health(updated_health)


if __name__ == "__main__":
    main()
