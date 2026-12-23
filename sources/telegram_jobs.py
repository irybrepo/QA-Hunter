from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup
from config import HEADERS

CHANNELS = [
    "qa_jobs",
    "for_qa",
    "qajobs_ua",
    "it_jobs_ua",
    "remote_jobs_ua",
    "jinni_jobs",
    "work_ua_it",
    "qa_ukraine",
]

QA_KEYWORDS = (
    "qa",
    "quality assurance",
    "manual",
    "tester",
    "тестувальник",
    "тестировщик",
)


def extract_clean_title(lines):
    """Return the first meaningful line skipping hashtag-only headers."""
    for line in lines:
        cleaned = line.strip()
        if cleaned and not cleaned.startswith("#"):
            return cleaned[:100]
    return lines[0][:100] if lines else "QA Vacancy (Telegram)"


def fetch_channel(channel):
    """Fetch and parse a single public Telegram channel."""
    url = "https://t.me" + "/s/" + channel
    try:
        response = requests.get(url, headers=HEADERS, timeout=6)
        if response.status_code != 200:
            print(f"[WARN] Telegram @{channel}: HTTP {response.status_code}")
            return False, []
    except requests.RequestException as exc:
        print(f"[WARN] Telegram @{channel}: {exc}")
        return False, []

    soup = BeautifulSoup(response.text, "html.parser")
    messages = soup.select("div.tgme_widget_message_wrap")
    if not messages:
        return False, []

    channel_jobs = []
    for msg in messages[-30:]:
        text_el = msg.select_one("div.tgme_widget_message_text")
        link_el = msg.select_one("a.tgme_widget_message_date")

        if not text_el or not link_el:
            continue

        full_text = text_el.get_text("\n", strip=True)
        lower_text = full_text.lower()

        if not any(kw in lower_text for kw in QA_KEYWORDS):
            continue

        lines = [line.strip() for line in full_text.split("\n") if line.strip()]
        title = extract_clean_title(lines)
        post_url = link_el.get("href", "")
        time_el = link_el.select_one("time")
        pub_date = time_el.get("datetime", "") if time_el else ""

        channel_jobs.append({
            "title": title,
            "company_name": f"@{channel}",
            "location": "",
            "url": post_url,
            "date": pub_date,
            "description": full_text,
            "source": "Telegram",
        })

    return True, channel_jobs


def get_jobs():
    """Fetch and normalize QA jobs from public Telegram channels concurrently."""
    normalized_jobs = []
    successful_channels = 0

    with ThreadPoolExecutor(max_workers=len(CHANNELS)) as executor:
        futures = {executor.submit(fetch_channel, ch): ch for ch in CHANNELS}
        for future in as_completed(futures):
            ok, jobs = future.result()
            if ok:
                successful_channels += 1
                normalized_jobs.extend(jobs)

    if successful_channels == 0:
        raise RuntimeError("All Telegram channels failed or returned no web preview")

    return normalized_jobs
