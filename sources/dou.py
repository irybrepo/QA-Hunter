import cloudscraper
from bs4 import BeautifulSoup
from config import HEADERS


def get_jobs():
    """Fetch and normalize QA jobs from DOU vacancies page."""
    url = "https://jobs.dou.ua/vacancies/?category=QA"
    scraper = cloudscraper.create_scraper()
    response = scraper.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    normalized_jobs = []

    for item in soup.select("li.l-vacancy"):
        title_el = item.select_one("a.vt")
        if not title_el:
            continue

        title = title_el.get_text(strip=True)
        link = title_el.get("href", "").strip()

        company_el = item.select_one("a.company")
        company = company_el.get_text(strip=True) if company_el else "DOU Employer"

        cities_el = item.select_one("span.cities")
        location = cities_el.get_text(" ", strip=True) if cities_el else "Ukraine"

        date_el = item.select_one("div.date")
        pub_date = date_el.get_text(strip=True) if date_el else ""

        desc_el = item.select_one("div.sh-info")
        description = desc_el.get_text(" ", strip=True) if desc_el else ""

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": location,
            "url": link,
            "date": pub_date,
            "description": description,
            "source": "DOU"
        })

    return normalized_jobs
