import requests
from bs4 import BeautifulSoup
from config import HEADERS


def get_jobs():
    """Fetch and normalize QA jobs from Dev.bg (Eastern Europe / Remote EET)."""
    url = "https://dev.bg"
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    normalized_jobs = []

    for card in soup.select("div.job-list-item"):
        title_el = card.select_one("h6.job-title")
        link_el = card.select_one("a.overlay-link")
        company_el = card.select_one("span.company-name")
        loc_el = card.select_one("span.badge")

        if not title_el or not link_el:
            continue

        title = title_el.get_text(strip=True)
        link = link_el.get("href", "").strip()
        company = company_el.get_text(strip=True) if company_el else "Dev.bg Employer"
        location = loc_el.get_text(" ", strip=True) if loc_el else "Europe / Remote"

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": location,
            "url": link,
            "date": "",
            "description": "",
            "source": "Dev.bg"
        })

    return normalized_jobs
