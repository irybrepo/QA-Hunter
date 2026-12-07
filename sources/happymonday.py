import re
import json
from datetime import datetime, timedelta, timezone
import requests
from bs4 import BeautifulSoup
from config import HEADERS

BASE_URL = "https://happymonday.ua"
SEARCH_URL = "https://happymonday.ua"


def _parse_relative_date_iso(text):
    now = datetime.now(timezone.utc)
    if not text:
        return None

    lower_text = text.lower().strip()
    if any(k in lower_text for k in ["годин", "хвилин", "щойно", "сьогодні", "hour", "minute", "today"]):
        return now.isoformat()
    if any(k in lower_text for k in ["вчора", "yesterday"]):
        return (now - timedelta(days=1)).isoformat()

    match = re.search(r"(\d+)\s*(дн|день|days?)", lower_text)
    if match:
        days = int(match.group(1))
        return (now - timedelta(days=days)).isoformat()

    return None


def _extract_location(card_text):
    loc_match = re.search(
        r"Віддалений\s+([A-Za-zА-Яа-яІіЇїЄєҐґ\s\-]+?\(([A-Za-zА-Яа-яІіЇїЄєҐґ]+)\))",
        card_text,
    )
    if loc_match:
        full_loc = loc_match.group(1).strip()
        country = loc_match.group(2).strip().lower()
        if country not in {"ukraine", "україна", "украина"}:
            return None
        return f"Remote ({full_loc})"
    return "Ukraine / Remote"


def get_jobs():
    request_headers = dict(HEADERS)
    request_headers["Accept-Language"] = "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7"

    response = requests.get(SEARCH_URL, headers=request_headers, timeout=20)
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
                date_posted = item.get("datePosted")
                description = BeautifulSoup(item.get("description", ""), "html.parser").get_text(" ", strip=True)

                jobs.append({
                    "source": "Happy Monday",
                    "title": title,
                    "company_name": company,
                    "location": "Ukraine / Remote",
                    "url": url,
                    "date": date_posted,
                    "description": description,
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

        card = link.find_parent(["article", "div", "li"])
        if not card:
            continue

        card_text = " ".join(card.get_text(" ", strip=True).split())
        if "Віддалений" not in card_text and "Remote" not in card_text:
            continue

        location = _extract_location(card_text)
        if location is None:
            continue

        heading = card.find(["h2", "h3", "h4"])
        title = heading.get_text(strip=True) if heading else link.get_text(strip=True)

        if not title or len(title) < 3 or title.lower() in {"податися", "детальніше"}:
            continue

        company_name = "Unknown"
        img = card.find("img", alt=True)
        if img and img["alt"].strip():
            company_name = re.sub(r"\s*logo\s*$", "", img["alt"], flags=re.IGNORECASE).strip()

        date_iso = _parse_relative_date_iso(card_text)

        seen_urls.add(full_url)
        jobs.append({
            "source": "Happy Monday",
            "title": title,
            "company_name": company_name,
            "location": location,
            "url": full_url,
            "date": date_iso,
            "description": card_text,
        })

    return jobs


if __name__ == "__main__":
    fetched = get_jobs()
    print(f"Fetched {len(fetched)} jobs from Happy Monday")
    for j in fetched:
        print(j)

