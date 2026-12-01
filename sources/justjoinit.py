import requests
from config import HEADERS


def get_jobs():
    """Fetch and normalize remote QA/Testing jobs from Just Join IT API."""
    url = "https://justjoin.it"
    params = {
        "categories": "testing",
        "workplaceTypes": "remote",
        "perPage": 100,
        "page": 1
    }
    headers = {**HEADERS, "Accept": "application/json", "Version": "2"}
    response = requests.get(url, params=params, headers=headers, timeout=15)
    response.raise_for_status()

    payload = response.json()
    items = payload.get("data", []) if isinstance(payload, dict) else payload
    normalized_jobs = []

    for item in items:
        slug = item.get("slug") or item.get("id")
        if not slug:
            continue

        title = (item.get("title") or "").strip()
        company = (item.get("companyName") or "JustJoinIT Employer").strip()
        published_at = item.get("publishedAt") or item.get("createdAt") or ""
        skills = ", ".join(s.get("name", "") for s in item.get("requiredSkills", []) if isinstance(s, dict))

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": "Remote (EU / JustJoinIT)",
            "url": f"https://justjoin.it{slug}",
            "date": published_at,
            "description": f"Remote testing role. Skills: {skills}",
            "source": "JustJoinIT"
        })

    return normalized_jobs
