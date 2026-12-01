import requests
from bs4 import BeautifulSoup
from config import HEADERS

# List of public QA and IT job channels on Telegram
CHANNELS = [
    "qa_jobs_ua",
    "for_qa",
    "qajobs",
    "remote_ua_jobs",
    "djinni_jobs_qa"
]

QA_KEYWORDS = ("qa", "quality assurance", "sdet", "automation", "aqa", "тестувальник", "тестировщик")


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

        # Process the last 20 messages from each channel
        for msg in messages[-20:]:
            text_el = msg.select_one("div.tgme_widget_message_text")
            link_el = msg.select_one("a.tgme_widget_message_date")
            time_el = msg.select_one("time")

            if not text_el or not link_el:
                continue

            full_text = text_el.get_text("\n", strip=True)
            lower_text = full_text.lower()

            # Filter only posts related to QA vacancies
            if not any(kw in lower_text for kw in QA_KEYWORDS):
                continue

            # Use the first non-empty line as the job title
            lines = [line.strip() for line in full_text.split("\n") if line.strip()]
            title = lines[:100] if lines else "QA Vacancy (Telegram)"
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
