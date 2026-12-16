from concurrent.futures import ThreadPoolExecutor, as_completed
import html
import logging
import time
import requests
from requests.adapters import HTTPAdapter
from config import HEADERS

logger = logging.getLogger(__name__)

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

MAX_WORKERS = 20
REQUEST_TIMEOUT = 5
API_BASE = "https://boards-api.greenhouse.io/v1/boards"


def _create_session() -> requests.Session:
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=MAX_WORKERS, pool_maxsize=MAX_WORKERS)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    return session


def _fetch_company_jobs(session: requests.Session, raw_company: str) -> tuple[str, list[dict]]:
    company = raw_company.strip().lower()
    if not company:
        return company, []

    url = f"{API_BASE}/{company}/jobs?content=true"
    start = time.perf_counter()
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        elapsed = time.perf_counter() - start

        if response.status_code == 404:
            logger.debug(f"[Greenhouse] Dead board (404): {company}")
            return company, []

        if response.status_code != 200:
            logger.debug(f"[Greenhouse] HTTP {response.status_code} for {company} ({elapsed:.2f}s)")
            return company, []

        if elapsed > 3.0:
            logger.debug(f"[Greenhouse] Slow response for {company}: {elapsed:.2f}s")

        return company, response.json().get("jobs", [])

    except requests.Timeout:
        logger.debug(f"[Greenhouse] Timeout (>{REQUEST_TIMEOUT}s): {company}")
        return company, []
    except requests.RequestException as exc:
        logger.debug(f"[Greenhouse] Request error for {company}: {exc}")
        return company, []


def get_jobs():
    """Fetch QA jobs concurrently from companies' public Greenhouse Boards API."""
    start_total = time.perf_counter()
    normalized_jobs = []
    seen_urls = set()

    with _create_session() as session:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [
                executor.submit(_fetch_company_jobs, session, company)
                for company in GREENHOUSE_COMPANIES
            ]

            for future in as_completed(futures):
                company, jobs = future.result()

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

    total_elapsed = time.perf_counter() - start_total
    logger.info(f"[Greenhouse] Fetched {len(normalized_jobs)} QA jobs in {total_elapsed:.2f}s")
    return normalized_jobs
