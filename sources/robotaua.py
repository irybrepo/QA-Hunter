from curl_cffi import requests
from config import HEADERS


REMOTE_KEYWORDS = (
    "remote", "віддален", "дистанційн", "удаленн", "work from home", "wfh"
)


def _is_remote_item(item):
    """Verify whether a Robota.ua vacancy JSON item explicitly indicates remote work."""
    if item.get("isRemote") is True or item.get("remote") is True:
        return True

    schedules = item.get("schedules") or []
    for sched in schedules:
        if isinstance(sched, dict):
            sched_id = str(sched.get("id", ""))
            sched_name = str(sched.get("name", "")).lower()
            if sched_id == "3" or any(kw in sched_name for kw in REMOTE_KEYWORDS):
                return True
        elif str(sched) == "3" or any(kw in str(sched).lower() for kw in REMOTE_KEYWORDS):
            return True

    badges = item.get("badges") or []
    for badge in badges:
        badge_text = str(badge.get("name") if isinstance(badge, dict) else badge).lower()
        if any(kw in badge_text for kw in REMOTE_KEYWORDS):
            return True

    title_and_desc = f"{item.get('name', '')} {item.get('shortDescription', '')}".lower()
    return any(kw in title_and_desc for kw in REMOTE_KEYWORDS)


def get_jobs():
    """Fetch and normalize remote QA jobs from Robota.ua API."""
    base_api = "https://api." + "robota.ua"
    url = f"{base_api}/vacancy/search"

    payload = {
        "keyWords": "QA",
        "scheduleIds": ["3"],
        "count": 100,
        "page": 0
    }
    headers = {
        **HEADERS,
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "Origin": "https://robota.ua",
        "Referer": "https://robota.ua"
    }

    response = requests.post(
        url,
        json=payload,
        headers=headers,
        impersonate="chrome",
        timeout=15
    )
    response.raise_for_status()

    data = response.json()
    documents = data.get("documents", [])
    normalized_jobs = []

    web_base = "https://" + "robota.ua"

    for item in documents:
        vac_id = item.get("id")
        if not vac_id:
            continue

        if not _is_remote_item(item):
            continue

        title = (item.get("name") or "").strip()
        company = (item.get("companyName") or "Robota.ua Employer").strip()
        city = (item.get("cityName") or "Ukraine").strip()
        pub_date = item.get("date") or item.get("sortDate") or ""
        short_desc = (item.get("shortDescription") or "").strip()
        company_id = item.get("companyId") or 0

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": f"{city} (Remote)",
            "url": f"{web_base}/company{company_id}/vacancy{vac_id}",
            "date": pub_date,
            "description": short_desc,
            "source": "Robota.ua"
        })

    return normalized_jobs
