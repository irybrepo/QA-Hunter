import requests
from config import HEADERS


def get_jobs():
    """Fetch and normalize remote QA jobs from Robota.ua API."""
    url = "https://robota.ua"
    params = {
        "keyWords": "QA",
        "scheduleIds": "3",  # Remote work schedule on Robota.ua
        "count": 100
    }
    headers = {**HEADERS, "Accept": "application/json"}
    response = requests.get(url, params=params, headers=headers, timeout=15)
    response.raise_for_status()

    data = response.json()
    documents = data.get("documents", [])
    normalized_jobs = []

    for item in documents:
        vac_id = item.get("id")
        if not vac_id:
            continue

        title = (item.get("name") or "").strip()
        company = (item.get("companyName") or "Robota.ua Employer").strip()
        city = (item.get("cityName") or "Ukraine").strip()
        pub_date = item.get("date") or item.get("sortDate") or ""
        short_desc = (item.get("shortDescription") or "").strip()

        normalized_jobs.append({
            "title": title,
            "company_name": company,
            "location": f"{city}, Remote",
            "url": f"https://robota.ua{item.get('companyId', 0)}/vacancy{vac_id}",
            "date": pub_date,
            "description": f"Remote QA vacancy. {short_desc}",
            "source": "Robota.ua"
        })

    return normalized_jobs
