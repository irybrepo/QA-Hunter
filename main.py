import os
import sys
import warnings
warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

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
from notifiers.telegram import notify_new_jobs


def fetch_safely(source_name, fetch_func):
    try:
        jobs = fetch_func()
        print(f"[OK] {source_name}: {len(jobs)} jobs")
        return jobs
    except Exception as e:
        print(f"[ERROR] {source_name}: {e}")
        return []


def main():
    dry_run = "--dry-run" in sys.argv

    sources = [
        ("Djinni", get_djinni_jobs),
        ("DOU", get_dou_jobs),
        ("Lobby X", get_lobbyx_jobs),
        ("Robota.ua", get_robotaua_jobs),
        ("Happy Monday", get_happymonday_jobs),
        ("Telegram", get_telegram_jobs),
        ("Just Join IT", get_justjoinit_jobs),
        ("No Fluff Jobs", get_nofluffjobs_jobs),
        ("Dev.bg", get_devbg_jobs),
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

    all_jobs = []
    for name, func in sources:
        all_jobs += fetch_safely(name, func)

    unique_jobs = remove_duplicates(all_jobs)
    qa_jobs = filter_qa_jobs(unique_jobs)

    print("-" * 60)
    print(f"Total unique jobs fetched: {len(unique_jobs)}")
    print(f"Relevant Manual QA jobs (<= 14 days, UA-friendly): {len(qa_jobs)}")

    if dry_run:
        print("[DRY-RUN] Skipping Telegram notification and history save.")
        for job in qa_jobs:
            if job.get("source") == "Happy Monday":
                print(f"  -> [Happy Monday] {job.get('title')} @ {job.get('company_name')} ({job.get('location')}) | {job.get('url')}")
        return

    bot_token = os.getenv("TG_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TG_CHAT_ID", "").strip()

    sent_history = load_sent_jobs()
    updated_history = notify_new_jobs(qa_jobs, bot_token, chat_id, sent_history)
    save_sent_jobs(updated_history)


if __name__ == "__main__":
    main()
