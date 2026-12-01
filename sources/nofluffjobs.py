import requests
from config import HEADERS


def get_jobs():
    """Fetch and normalize remote QA/Testing jobs from No Fluff Jobs API."""
    url = "https://nofluffjobs.com"
    params = {
        "salaryCurrency": "USD",
        "salaryPeriod": "month",
        "region": "pl"
    }
    payload = {
        "criteriaSearch": {
            "category": ["testing"],
            "requirement": ["remote"]
        },
        "page": 1,
        "pageSize": 100
    }
    headers = {**HEADERS, "Content-Type": "application/json", "Accept": "application/json"}
    response = requests.post(url, params=params, json=payload, headers=headers, timeout=15)
    response.raise_for_status()

    data = response.json()
    postings = data.get("postings", [])
    normalized_jobs = []

    for item in postings:
        url_slug = item.get("url")
        if not url_slug:
            continue

        title = (item.get("title") or "").strip()
        company = (item.get("name") or "NoFluffJobs Employer").strip()
        posted_ts = item.get("posted") or item.get("renewed") or ""
        tiles = item.get("tiles", {}).get("values", [])
        tags = ", ".join(t.get("value", "") for t in tiles if isinstance(t, dict))

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": "Remote (EU / NoFluffJobs)",
            "url": f"https://nofluffjobs.com{url_slug}",
            "date": str(posted_ts),
            "description": f"Remote testing position. Tags: {tags}",
            "source": "NoFluffJobs"
        })

    return normalized_jobs
