import html
import requests
from config import HEADERS

GREENHOUSE_COMPANIES = [
    "gitlab", "wikimedia", "canonical", "elastic", "grafana",
    "hashicorp", "datadog", "cloudflare", "twilio", "okta",
    "stripe", "coinbase", "kraken", "binance", "chainalysis",
    "consensys", "ledger", "monzo", "wise", "revolut",
    "n26", "klarna", "adyen", "checkout", "mollie",
    "grammarly", "preply", "macpaw", "ajaxsystems", "airslate",
    "pdffiller", "depositphotos", "restream", "peopleai", "gitkraken",
    "miro", "figma", "dropbox", "asana", "monday",
    "contentful", "braze", "amplitude", "mixpanel", "segment",
    "intercom", "zendesk", "hubspot", "pipedrive", "bolt",
    "wolt", "glovo", "deliveroo", "skyscanner", "booking",
    "supercell", "king", "rovio", "playrix", "plarium",
    "wargaming", "ubisoft", "electronicarts", "zynga", "scopely",
    "niantic", "riotgames", "blizzard", "epicgames", "unity"
]

QA_TITLE_KEYWORDS = (
    "qa", "quality assurance", "tester", "test engineer",
    "quality engineer", "manual", "mobile qa"
)


def get_jobs():
    """Fetch QA jobs directly from companies' public Greenhouse Boards API."""
    normalized_jobs = []
    seen_urls = set()

    for raw_company in GREENHOUSE_COMPANIES:
        company = raw_company.strip().lower()
        if not company:
            continue

        api_host = "https://boards-api." + "greenhouse.io"
        url = f"{api_host}/v1/boards/{company}/jobs?content=true"
        try:
            response = requests.get(url, headers=HEADERS, timeout=10)
            if response.status_code != 200:
                continue
            jobs = response.json().get("jobs", [])
        except requests.RequestException:
            continue

        for job in jobs:
            title = (job.get("title") or "").strip()
            title_lower = title.lower()

            if not any(kw in title_lower for kw in QA_TITLE_KEYWORDS):
                continue

            job_url = (job.get("absolute_url") or "").strip()
            if not job_url or job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            location_obj = job.get("location") or {}
            location = (location_obj.get("name") or "Remote").strip()

            raw_content = job.get("content") or ""
            description = html.unescape(raw_content)

            normalized_jobs.append({
                "title": title,
                "company_name": company.capitalize(),
                "location": location,
                "url": job_url,
                "date": job.get("updated_at", ""),
                "description": description,
                "source": "Greenhouse"
            })

    return normalized_jobs
