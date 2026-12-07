import re
import json
from datetime import datetime
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://happymonday.ua"
SEARCH_URL = "https://happymonday.ua/jobs-search/category=qa;location=remote"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7",
}


def _parse_days_old(text):
    if not text:
        return 99

    lower_text = text.lower().strip()
    if any(k in lower_text for k in ["годин", "хвилин", "щойно", "сьогодні", "hour", "minute", "today"]):
        return 0
    if any(k in lower_text for k in ["вчора", "yesterday"]):
        return 1

    match = re.search(r"(\d+)\s*(дн|день|days?)", lower_text)
    if match:
        return int(match.group(1))

    return 99


def _extract_location(card_text):
    loc_match = re.search(
        r"Віддалений\s+([A-Za-zА-Яа-яІіЇїЄєҐґ\s\-]+?\([A-Za-zА-Яа-яІіЇїЄєҐґ]+\))",
        card_text,
    )
    if loc_match:
        return f"Remote ({loc_match.group(1).strip()})"
    return "Ukraine / Remote"


def get_jobs():
    response = requests.get(SEARCH_URL, headers=HEADERS, timeout=20)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    jobs = []
    seen_urls = set()

    # Strategy 1: Parse JSON-LD structured data if available
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") != "JobPosting":
                    continue
                url = item.get("url", "")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)

                title = item.get("title", "").strip()
                org = item.get("hiringOrganization", {})
                company = org.get("name", "Unknown").strip() if isinstance(org, dict) else "Unknown"

                days_old = 99
                date_posted = item.get("datePosted")
                if date_posted:
                    try:
                        posted_dt = datetime.fromisoformat(date_posted[:10])
                        days_old = max(0, (datetime.now() - posted_dt).days)
                    except ValueError:
                        pass

                jobs.append({
                    "source": "Happy Monday",
                    "title": title,
                    "company_name": company,
                    "location": "Ukraine / Remote",
                    "url": url,
                    "days_old": days_old,
                })
        except (json.JSONDecodeError, TypeError):
            continue

    if jobs:
        return jobs

    # Strategy 2: Parse HTML job cards
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/jobs/" not in href or "jobs-search" in href:
            continue

        full_url = href if href.startswith("http") else f"{BASE_URL}{href}"
        if full_url in seen_urls:
            continue

        # Walk up to find the card container
        card = link.find_parent(["article", "div", "li"])
        if not card:
            continue

        card_text = " ".join(card.get_text(" ", strip=True).split())
        if "Віддалений" not in card_text and "Remote" not in card_text:
            continue

        heading = card.find(["h2", "h3", "h4"])
        title = heading.get_text(strip=True) if heading else link.get_text(strip=True)

        if not title or len(title) < 3 or title.lower() in {"податися", "детальніше"}:
            continue

        # Extract company name (usually follows title or sits in a company link/logo alt)
        company_name = "Unknown"
        img = card.find("img", alt=True)
        if img and img["alt"].strip():
            company_name = re.sub(r"\s*logo\s*$", "", img["alt"], flags=re.IGNORECASE).strip()

        days_old = _parse_days_old(card_text)
        location = _extract_location(card_text)

        seen_urls.add(full_url)
        jobs.append({
            "source": "Happy Monday",
            "title": title,
            "company_name": company_name,
            "location": location,
            "url": full_url,
            "days_old": days_old,
        })

    return jobs


if __name__ == "__main__":
    fetched = get_jobs()
    print(f"Fetched {len(fetched)} jobs from Happy Monday")
    for j in fetched:
        print(j)
