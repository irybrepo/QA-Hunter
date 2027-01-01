import threading
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import DEFAULT_TIMEOUT, HEADERS

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    cffi_requests = None

RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
_thread_local = threading.local()


def create_http_session(retries=2, backoff_factor=0.5):
    session = requests.Session()
    session.headers.update(HEADERS)
    retry_strategy = Retry(
        total=retries,
        backoff_factor=backoff_factor,
        status_forcelist=list(RETRY_STATUS_CODES),
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=10, pool_maxsize=10)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def get_thread_session():
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = create_http_session()
        _thread_local.session = session
    return session


def fetch_json_with_retry(url, params=None, headers=None, retries=2, backoff_factor=0.5, use_cffi=True):
    """Fetch JSON via curl_cffi (if enabled/installed) or thread-local requests.Session with retries."""
    last_exc = None
    for attempt in range(retries + 1):
        try:
            if use_cffi and cffi_requests is not None:
                resp = cffi_requests.get(
                    url,
                    params=params,
                    headers=headers,
                    impersonate="chrome",
                    timeout=12,
                )
            else:
                session = get_thread_session()
                resp = session.get(url, params=params, headers=headers, timeout=DEFAULT_TIMEOUT)

            if resp.status_code in RETRY_STATUS_CODES and attempt < retries:
                time.sleep(backoff_factor * (2 ** attempt))
                continue

            resp.raise_for_status()
            if not resp.text or not resp.text.strip():
                raise ValueError(f"Empty response body (status {resp.status_code}) from {resp.url}")
            try:
                return resp.json()
            except Exception as exc:
                preview = resp.text[:200].replace("\n", " ")
                raise ValueError(f"Non-JSON response (status {resp.status_code}): {preview}") from exc
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(backoff_factor * (2 ** attempt))
                continue
            raise last_exc
