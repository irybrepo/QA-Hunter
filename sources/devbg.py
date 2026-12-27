import re
from datetime import date, datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo
import cloudscraper
from bs4 import BeautifulSoup
from config import HEADERS

DEVBG_BASE_URL = "https://dev.bg"
DEVBG_QA_URL = DEVBG_BASE_URL + "/company/jobs/quality-assurance/"

BG_MONTHS = {
    "яну": 1,
    "фев": 2,
    "мар": 3,
    "апр": 4,
    "май": 5,
    "юни": 6,
    "юли": 7,
    "авг": 8,
    "сеп": 9,
    "окт": 10,
    "ное": 11,
    "дек": 12,
}


def parse_bg_date(raw_date: str, today: Optional[date] = None) -> str:
    """Convert Bulgarian short date like '25 дек.' into ISO 'YYYY-MM-DD'."""
    if not raw_date:
        return ""

    text = raw_date.strip().lower().rstrip(".")
    match = re.search(r"(\d{1,2})\s+([а-я]+)", text)
    if not match:
        return ""

    day = int(match.group(1))
    month_abbr = match.group(2)[:3]
    month = BG_MONTHS.get(month_abbr)
    if not month:
        return ""

    ref_today = today or datetime.now(ZoneInfo("Europe/Sofia")).date()
    try:
        parsed = date(ref_today.year, month, day)
        if parsed > ref_today + timedelta(days=1):
            parsed = parsed.replace(year=parsed.year - 1)
    except ValueError:
        return ""

    return parsed.isoformat()


def parse_devbg_html(html: str, today: Optional[date] = None) -> List[dict]:
    """Parse job cards from a DEV.BG category HTML page."""
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    seen_urls = set()

    for card in soup.select("div.job-list-item"):
        title_el = card.select_one("h6.job-title")
        link_el = card.select_one("a.overlay-link[href]")
        if not title_el or not link_el:
            continue

        title = title_el.get_text(" ", strip=True)
        url = link_el.get("href", "").strip()
        if url.startswith("/"):
            url = DEVBG_BASE_URL + url
        if not title or not url or url in seen_urls:
            continue
        seen_urls.add(url)

        company_el = card.select_one("span.company-name")
        company_name = company_el.get_text(" ", strip=True) if company_el else "Unknown"

        date_el = card.select_one("span.date")
        raw_date = date_el.get_text(" ", strip=True) if date_el else ""
        published_at = parse_bg_date(raw_date, today=today)

        badges = [
            badge.get_text(" ", strip=True)
            for badge in card.select("div.tags-wrap span.badge")
            if badge.get_text(" ", strip=True)
        ]
        if badges:
            location = ", ".join(badges)
            if "bulgaria" not in location.lower():
                location = f"{location}, Bulgaria"
        else:
            location = "Bulgaria"

        jobs.append(
            {
                "title": title,
                "company_name": company_name,
                "location": location,
                "url": url,
                "date": published_at,
                "source": "DEV.BG",
            }
        )

    return jobs


def get_jobs() -> List[dict]:
    scraper = cloudscraper.create_scraper()
    response = scraper.get(DEVBG_QA_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return parse_devbg_html(response.text)
