from curl_cffi import requests
from config import HEADERS


def get_jobs():
    """Fetch and normalize remote QA jobs from Robota.ua API."""
    base_api = "https://api." + "robota.ua"
    url = f"{base_api}/vacancy/search"

    payload = {
        "keyWords": "QA",
        "scheduleIds": ["3"],  # Remote work schedule on Robota.ua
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

        title = (item.get("name") or "").strip()
        company = (item.get("companyName") or "Robota.ua Employer").strip()
        city = (item.get("cityName") or "Ukraine").strip()
        pub_date = item.get("date") or item.get("sortDate") or ""
        short_desc = (item.get("shortDescription") or "").strip()
        company_id = item.get("companyId") or 0

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": f"{city}, Remote",
            "url": f"{web_base}/company{company_id}/vacancy{vac_id}",
            "date": pub_date,
            "description": f"Remote QA vacancy. {short_desc}",
            "source": "Robota.ua"
        })

    return normalized_jobs
