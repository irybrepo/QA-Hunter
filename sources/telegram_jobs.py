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
    "qa_ukraine"
]

QA_KEYWORDS = ("qa", "quality assurance", "manual", "tester", "тестувальник", "тестировщик")


def get_jobs():
    """Fetch and normalize QA jobs from public Telegram channels web preview."""
    normalized_jobs = []

    for channel in CHANNELS:
        url = f"https://t.me{channel}"
        try:
            response = requests.get(url, headers=HEADERS, timeout=15)
            if response.status_code != 200:
                continue
        except requests.RequestException:
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        messages = soup.select("div.tgme_widget_message_wrap")

        for msg in messages[-30:]:
            text_el = msg.select_one("div.tgme_widget_message_text")
            link_el = msg.select_one("a.tgme_widget_message_date")
            time_el = msg.select_one("time")

            if not text_el or not link_el:
                continue

            full_text = text_el.get_text("\n", strip=True)
            lower_text = full_text.lower()

            if not any(kw in lower_text for kw in QA_KEYWORDS):
                continue

            lines = [line.strip() for line in full_text.split("\n") if line.strip()]
            title = lines[0][:100] if lines else "QA Vacancy (Telegram)"
            post_url = link_el.get("href", "")
            pub_date = time_el.get("datetime", "") if time_el else ""

            normalized_jobs.append({
                "title": title,
                "company_name": f"@{channel}",
                "location": "Ukraine / Remote",
                "url": post_url,
                "date": pub_date,
                "description": full_text,
                "source": "Telegram"
            })

    return normalized_jobs
