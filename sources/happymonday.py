import html
import math
import sys
from pathlib import Path
from bs4 import BeautifulSoup

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import HEADERS

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    cffi_requests = None

import requests

FEED_URL = "https://happymonday.ua" + "/jobs-feed.json"
QA_KEYWORDS = ("qa", "quality assurance", "tester", "testing", "тестувальн", "тестиров", "sdet")


def _fetch_json(url, params, headers):
    if cffi_requests is not None:
        resp = cffi_requests.get(
            url,
            params=params,
            headers=headers,
            impersonate="chrome",
            timeout=20,
        )
    else:
        resp = requests.get(url, params=params, headers=headers, timeout=20)

    resp.raise_for_status()
    if not resp.text or not resp.text.strip():
        raise ValueError(f"Empty response body (status {resp.status_code}) from {resp.url}")
    try:
        return resp.json()
    except Exception as exc:
        preview = resp.text[:200].replace("\n", " ")
        raise ValueError(f"Non-JSON response (status {resp.status_code}): {preview}") from exc


def _is_qa_role(item):
    title = (item.get("title") or "").lower()
    categories = " ".join(
        str(c.get("name", "")) + " " + str(c.get("slug", ""))
        for c in (item.get("categories") or [])
        if isinstance(c, dict)
    ).lower()
    combined = f"{title} {categories}"
    return any(kw in combined for kw in QA_KEYWORDS)


def _is_remote_role(item):
    formats = [str(f).lower() for f in (item.get("job_format") or [])]
    if "remote" in formats:
        return True
    title = (item.get("title") or "").lower()
    return any(kw in title for kw in ("remote", "віддален"))


def _clean_description(raw_html):
    if not raw_html:
        return ""
    return " ".join(BeautifulSoup(raw_html, "html.parser").get_text(" ", strip=True).split())


def get_jobs():
    """Fetch active remote QA jobs from Happy Monday official public JSON feed."""
    request_headers = {
        "User-Agent": HEADERS.get("User-Agent", "Mozilla/5.0"),
        "Accept": "application/json",
    }

    all_jobs = []
    seen_urls = set()
    page = 1
    per_page = 100
    max_pages = 15

    while page <= max_pages:
        payload = _fetch_json(
            FEED_URL,
            {"page": page, "per_page": per_page},
            request_headers,
        )
        items = payload.get("data") or []
        meta = payload.get("meta") or {}

        for item in items:
            url = (item.get("url") or "").split("?")[0]
            if not url or url in seen_urls:
                continue

            if not _is_qa_role(item) or not _is_remote_role(item):
                continue

            seen_urls.add(url)
            company_obj = item.get("company")
            company_name = (
                company_obj.get("name", "Unknown").strip()
                if isinstance(company_obj, dict)
                else "Unknown"
            )
            cities = [
                c.get("name", "").strip()
                for c in (item.get("cities") or [])
                if isinstance(c, dict) and c.get("name")
            ]
            location = f"Remote ({', '.join(cities)})" if cities else "Ukraine / Remote"

            all_jobs.append({
                "source": "Happy Monday",
                "title": html.unescape((item.get("title") or "").strip()),
                "company_name": html.unescape(company_name),
                "location": location,
                "url": url,
                "date": item.get("published_at") or item.get("updated_at"),
                "description": _clean_description(item.get("description")),
            })

        total = int(meta.get("total") or 0)
        total_pages = math.ceil(total / per_page) if total > 0 else 1
        if page >= total_pages or not items:
            break
        page += 1

    return all_jobs


if __name__ == "__main__":
    fetched = get_jobs()
    print(f"Fetched {len(fetched)} jobs from Happy Monday")
    for j in fetched:
        print(j)
