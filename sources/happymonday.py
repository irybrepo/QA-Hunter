import re
import json
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup
from config import HEADERS

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    cffi_requests = None

try:
    import cloudscraper
except ImportError:
    cloudscraper = None

import requests

BASE_URL = "https://happymonday.ua"
SEARCH_URLS = [
    f"{BASE_URL}/jobs-search/qa-manual",
    f"{BASE_URL}/jobs-search/qa-automation",
]


def _fetch_html(url, headers):
    if cffi_requests is not None:
        resp = cffi_requests.get(
            url,
            headers=headers,
            impersonate="chrome",
            timeout=20,
        )
        resp.raise_for_status()
        return resp.text

    if cloudscraper is not None:
        scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "darwin", "desktop": True}
        )
        resp = scraper.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
        return resp.text

    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.text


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
        r"(?:Віддалений|Віддалено|Remote)\s+([A-Za-zА-Яа-яІіЇїЄєҐґ\s,\-]+?\(([A-Za-zА-Яа-яІіЇїЄєҐґ\s,]+)\))",
        card_text,
        flags=re.IGNORECASE,
    )
    if loc_match:
        full_loc = loc_match.group(1).strip()
        country = loc_match.group(2).strip().lower()
        if country not in {"ukraine", "україна", "украина"}:
            return None
        return f"Remote ({full_loc})"
    return "Ukraine / Remote"


def _find_job_card(link):
    curr = link.parent
    for _ in range(6):
        if not curr or curr.name in {"body", "html", "[document]"}:
            break
        txt = curr.get_text(" ", strip=True)
        # Ensure we found a single job card (has card footer markers, not multiple cards)
        if ("податися" in txt.lower() or "останнє оновлення" in txt.lower()) and len(txt) < 1500:
            return curr
        curr = curr.parent
    return None


def _parse_page(html_text, seen_urls):
    soup = BeautifulSoup(html_text, "html.parser")
    page_jobs = []

    # Strategy 1: Parse JSON-LD structured data if available
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") != "JobPosting":
                    continue
                url = item.get("url", "").split("?")[0]
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)

                title = item.get("title", "").strip()
                org = item.get("hiringOrganization", {})
                company = org.get("name", "Unknown").strip() if isinstance(org, dict) else "Unknown"
                date_posted = item.get("datePosted")
                description = BeautifulSoup(item.get("description", ""), "html.parser").get_text(" ", strip=True)

                page_jobs.append({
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

    if page_jobs:
        return page_jobs

    # Strategy 2: Parse HTML job cards
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/jobs/" not in href or "jobs-search" in href:
            continue

        clean_href = href.split("?")[0]
        full_url = clean_href if clean_href.startswith("http") else f"{BASE_URL}{clean_href}"
        if full_url in seen_urls:
            continue

        card = _find_job_card(link)
        if not card:
            continue

        card_text = " ".join(card.get_text(" ", strip=True).split())
        if not any(kw in card_text.lower() for kw in ["віддалений", "віддалено", "remote"]):
            continue

        location = _extract_location(card_text)
        if location is None:
            continue

        heading = card.find(["h2", "h3", "h4"])
        title = heading.get_text(strip=True) if heading else link.get_text(strip=True)

        if not title or len(title) < 3 or title.lower() in {"податися", "детальніше", "apply"}:
            continue

        company_name = "Unknown"
        img = card.find("img", alt=True)
        if img and img["alt"].strip():
            company_name = re.sub(r"\s*(logo|логотип)\s*$", "", img["alt"], flags=re.IGNORECASE).strip()

        date_iso = _parse_relative_date_iso(card_text)

        seen_urls.add(full_url)
        page_jobs.append({
            "source": "Happy Monday",
            "title": title,
            "company_name": company_name,
            "location": location,
            "url": full_url,
            "date": date_iso,
            "description": card_text,
        })

    return page_jobs


def get_jobs():
    request_headers = dict(HEADERS)
    request_headers.update({
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": f"{BASE_URL}/",
        "Upgrade-Insecure-Requests": "1",
    })

    all_jobs = []
    seen_urls = set()

    for search_url in SEARCH_URLS:
        html_text = _fetch_html(search_url, request_headers)
        all_jobs.extend(_parse_page(html_text, seen_urls))

    return all_jobs


if __name__ == "__main__":
    fetched = get_jobs()
    print(f"Fetched {len(fetched)} jobs from Happy Monday")
    for j in fetched:
        print(j)
