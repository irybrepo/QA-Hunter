from datetime import datetime, timezone
import requests

API_URL = "https://nofluffjobs.com"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://nofluffjobs.com",
    "Referer": "https://nofluffjobs.com/",
}


def get_jobs() -> list[dict]:
    payload = {
        "criteriaSearch": {
            "category": ["testing"],
            "employment": ["b2b", "permanent", "zlecenie"],
        },
        "page": 1,
        "pageSize": 50,
    }

    resp = requests.post(
        API_URL,
        params={"salaryCurrency": "USD", "salaryPeriod": "month", "region": "ua"},
        json=payload,
        headers=HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()

    jobs = []
    for item in data.get("postings", []):
        slug = (item.get("url") or "").lstrip("/")
        if not slug:
            continue

        title = item.get("title", "")
        company = item.get("name", "Unknown")
        fully_remote = item.get("fullyRemote", False)
        places = item.get("location", {}).get("places", [])
        is_remote = fully_remote or any(p.get("city") == "Remote" for p in places)

        posted_ts = item.get("posted")
        if posted_ts:
            published_at = datetime.fromtimestamp(posted_ts / 1000, tz=timezone.utc).isoformat()
        else:
            published_at = datetime.now(timezone.utc).isoformat()

        tiles = item.get("tiles", {})
        tile_values = tiles.get("values", []) if isinstance(tiles, dict) else []
        tags = [t.get("value", "") if isinstance(t, dict) else str(t) for t in tile_values]

        jobs.append({
            "title": title,
            "company_name": company,
            "url": f"https://nofluffjobs.com{slug}",
            "location": "Remote" if is_remote else "Poland / Hybrid",
            "description": " ".join(tags),
            "date": published_at,
            "source": "No Fluff Jobs",
        })

    return jobs
