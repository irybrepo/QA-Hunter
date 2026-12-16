import html
import re
import time
import requests
from config import UA_NATIVE_SOURCES
from storage.history import generate_job_hash


UA_SOURCE_KEYS = {s.strip().lower() for s in UA_NATIVE_SOURCES}


def format_job_message(job):
    source = (job.get("source") or "Unknown").strip()
    source_key = source.lower()
    is_ua = source_key in UA_SOURCE_KEYS

    title = html.escape(job.get("title") or "QA Engineer")
    company = html.escape(job.get("company_name") or "Unknown Company")
    url = (job.get("url") or "").strip()

    if is_ua:
        badge = "🇺🇦 <b>UA REMOTE</b>"
        default_loc = "Ukraine / Remote"
        loc_icon = "📍"
    else:
        badge = "🌍 <b>GLOBAL REMOTE</b>"
        default_loc = "Worldwide / Remote"
        loc_icon = "🗺"

    location = html.escape(job.get("location") or default_loc)
    priority_tag = "🔥 " if job.get("is_priority") else ""

    meta_parts = [f"{loc_icon} {location}"]
    days = job.get("days_old")
    if days is not None and days != 99:
        meta_parts.append(f"🕒 {days}d ago")
    meta_parts.append(f"📌 {html.escape(source)}")
    meta_line = " • ".join(meta_parts)

    lines = [
        f"{badge} | {priority_tag}<b>{title}</b>",
        f"🏢 {company}",
        meta_line,
        f"🔗 {html.escape(url)}",
    ]
    return "\n".join(lines)


def notify_new_jobs(jobs, bot_token, chat_id, sent_history):
    history = dict(sent_history or {})
    new_jobs = []
    seen_in_batch = set()

    for job in jobs:
        url = (job.get("url") or "").strip()
        if not url:
            continue

        job_hash = generate_job_hash(job.get("company_name"), job.get("title"))

        # Skip if already present by new 12-char hash, legacy URL, or current run
        if job_hash in history or url in history or job_hash in seen_in_batch:
            continue

        seen_in_batch.add(job_hash)
        new_jobs.append((job, job_hash))

    if not new_jobs:
        print("[INFO] No new jobs to send to Telegram.")
        return history

    raw_token = "".join((bot_token or "").split())
    match = re.search(r"(\d+:[A-Za-z0-9_-]+)", raw_token)
    clean_token = match.group(1) if match else raw_token
    clean_chat_id = (chat_id or "").strip()

    if not clean_token or not clean_chat_id:
        print("[WARN] TG_BOT_TOKEN or TG_CHAT_ID is missing. Skipping Telegram notifications.")
        return history

    host = "https://api." + "telegram.org"
    api_url = f"{host}/bot{clean_token}/sendMessage"
    sent_count = 0

    for job, job_hash in new_jobs:
        text = format_job_message(job)
        payload = {
            "chat_id": clean_chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }

        try:
            response = requests.post(api_url, json=payload, timeout=15)
            if response.status_code == 200:
                history[job_hash] = int(time.time())
                sent_count += 1
            else:
                print(f"[ERROR] Telegram API ({response.status_code}): {response.text}")
        except Exception as e:
            print(f"[ERROR] Failed to send Telegram message: {e}")

        time.sleep(1.5)

    print(f"[OK] Sent {sent_count}/{len(new_jobs)} new jobs to Telegram.")
    return history
