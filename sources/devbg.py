import cloudscraper
from bs4 import BeautifulSoup
from config import HEADERS


def get_jobs():
    """Fetch and normalize QA jobs from Dev.bg."""
    url = "https://dev.bg"
    scraper = cloudscraper.create_scraper()
    response = scraper.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    normalized_jobs = []

    for link_el in soup.select("a.overlay-link"):
        card = link_el.parent
        title_el = card.select_one("h6") or card.select_one(".job-title")
        if not title_el:
            continue

        title = title_el.get_text(strip=True)
        link = link_el.get("href", "").strip()
        company_el = card.select_one(".company-name")
        company = company_el.get_text(strip=True) if company_el else "Dev.bg Employer"

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": "Europe / Remote",
            "url": link,
            "date": "",
            "description": "",
            "source": "Dev.bg"
        })

    return normalized_jobs
