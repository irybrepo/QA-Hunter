HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

MAX_DAYS_OLD = 14

QA_KEYWORDS = [
    "qa", "quality assurance", "manual qa", "qa engineer",
    "qa analyst", "software tester", "test engineer",
    "manual tester", "mobile tester", "web tester",
    "qa manual", "tester", "quality engineer", "тестувальник", "тестировщик"
]

# Excluded only if explicitly present in the job title
EXCLUDE_TITLE_KEYWORDS = [
    "automation", "sdet", "aqa", "test automation",
    "qa automation", "automation engineer", "performance engineer",
    "load testing", "security engineer", "penetration",
    "nurse", "rn", "medicare", "medical", "clinical",
    "healthcare", "hospital", "pharmacy", "pharmaceutical",
    "manufacturing", "warehouse", "food safety", "call center"
]

# Strict geo-restrictions blocking candidates from Ukraine
BLOCKED_LOCATIONS = [
    "usa only", "us only", "united states only", "u.s. only",
    "must reside in the us", "must reside in the united states",
    "authorized to work in the united states", "authorized to work in the us",
    "uk only", "united kingdom only", "canada only",
    "must reside in the philippines", "philippines only",
    "latam only", "latin america only", "brazil only", "india only",
    "outside ukraine", "outside russia, belarus, and ukraine",
    "poland only", "only in poland", "residents of poland"
]

# Keywords used to boost Mobile and Manual QA roles to the top
PRIORITY_KEYWORDS = [
    "mobile", "ios", "android", "manual"
]

# Sources natively targeting the Ukrainian market
UA_NATIVE_SOURCES = {"Djinni", "DOU", "Lobby X", "Robota.ua", "Happy Monday", "Telegram"}

import os
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DEFAULT_TIMEOUT = (5, 12)  # (connect_timeout, read_timeout) in seconds
MAX_WORKERS = int(os.getenv("SCRAPER_MAX_WORKERS", "6"))


def create_http_session(retries=2, backoff_factor=0.5):
    session = requests.Session()
    session.headers.update(HEADERS)
    retry_strategy = Retry(
        total=retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=10, pool_maxsize=10)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session
