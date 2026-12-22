from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import requests
from config import HEADERS

ASHBY_COMPANIES = {
    "ashby": "Ashby",
    "linear": "Linear",
    "notion": "Notion",
    "vercel": "Vercel",
    "elevenlabs": "ElevenLabs",
    "perplexity": "Perplexity",
    "replit": "Replit",
    "supabase": "Supabase",
    "posthog": "PostHog",
    "sentry": "Sentry",
    "miro": "Miro",
    "ramp": "Ramp",
    "vanta": "Vanta",
    "mercury": "Mercury",
    "webflow": "Webflow",
    "loom": "Loom",
    "clickup": "ClickUp",
    "sanity": "Sanity",
    "pinecone": "Pinecone",
    "cohere": "Cohere",
    "lovable": "Lovable",
    "xero": "Xero",
    "lemonade": "Lemonade",
    "sierra": "Sierra",
    "uipath": "UiPath",
    "harvey": "Harvey",
    "plaid": "Plaid",
    "zapier": "Zapier",
    "netgear": "NETGEAR",
    "oyster": "Oyster",
    "dave": "Dave",
    "multiverse": "Multiverse",
    "coder": "Coder",
    "modal": "Modal",
    "resend": "Resend",
    "inngest": "Inngest",
    "neon": "Neon",
    "clerk": "Clerk",
    "workos": "WorkOS",
    "stytch": "Stytch",
    "depot": "Depot",
    "mintlify": "Mintlify",
    "speakeasy": "Speakeasy",
    "composio": "Composio",
    "e2b": "E2B",
    "langchain": "LangChain",
    "llamaindex": "LlamaIndex",
    "baseten": "Baseten",
    "fireworks": "Fireworks AI",
    "cerebras": "Cerebras",
    "runpod": "RunPod",
    "lambda": "Lambda",
    "crusoe": "Crusoe",
    "substack": "Substack",
    "kit": "Kit",
    "ghost": "Ghost",
    "plane": "Plane",
    "twenty": "Twenty",
    "infisical": "Infisical",
    "doppler": "Doppler",
    "railway": "Railway",
    "render": "Render",
    "bunny": "bunny.net",
    "mux": "Mux",
    "livekit": "LiveKit",
    "knock": "Knock",
    "iterable": "Iterable",
    "amplitude": "Amplitude",
    "fullstory": "FullStory",
    "checkly": "Checkly",
    "qawolf": "QA Wolf",
    "momentic": "Momentic",
}

API_BASE_URL = "https://api." + "ashbyhq.com" + "/posting-api/job-board"
MAX_WORKERS = 12
REQUEST_TIMEOUT = 8

QA_TITLE_PATTERN = re.compile(
    r"\b(qa|qae|qe|sqa|aqa|sdet|quality assurance|quality engineer|test engineer|test automation|qa automation|software tester|manual tester)\b",
    re.IGNORECASE,
)

EXCLUDED_TITLE_PATTERN = re.compile(
    r"\b(hardware|manufacturing|supplier|mechanical|electrical|test job)\b",
    re.IGNORECASE,
)


def _format_location(job):
    """Build an explicit location string without mislabeling Hybrid roles as Remote."""
    primary = (job.get("location") or "").strip()
    secondary = [
        (item.get("location") or "").strip()
        for item in (job.get("secondaryLocations") or [])
        if isinstance(item, dict) and item.get("location")
    ]
    all_locations = list(dict.fromkeys([loc for loc in [primary, *secondary] if loc]))
    joined_loc = " / ".join(all_locations)

    workplace = (job.get("workplaceType") or "").strip().lower()

    if workplace == "remote":
        if not joined_loc:
            return "Remote"
        return joined_loc if "remote" in joined_loc.lower() else f"Remote ({joined_loc})"

    if workplace == "hybrid":
        return f"Hybrid ({joined_loc})" if joined_loc else "Hybrid"

    if workplace == "onsite":
        return f"On-site ({joined_loc})" if joined_loc else "On-site"

    if job.get("isRemote") is True:
        return f"Remote ({joined_loc})" if joined_loc else "Remote"

    return joined_loc or "Unspecified"


def _fetch_board(session, slug, company_name):
    """Fetch and normalize Software QA roles from a single Ashby job board."""
    url = f"{API_BASE_URL}/{slug}"
    response = session.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    if response.status_code == 404:
        return False, []
    response.raise_for_status()

    payload = response.json()
    if not isinstance(payload, dict) or "jobs" not in payload:
        raise ValueError(f"Unexpected Ashby payload schema for '{slug}'")

    matched_jobs = []
    for job in payload.get("jobs", []):
        if job.get("isListed") is False:
            continue

        title = (job.get("title") or "").strip()
        if not title or not QA_TITLE_PATTERN.search(title):
            continue
        if EXCLUDED_TITLE_PATTERN.search(title):
            continue

        matched_jobs.append({
            "title": title,
            "company_name": company_name,
            "location": _format_location(job),
            "url": job.get("jobUrl", ""),
            "date": job.get("publishedAt", ""),
            "description": job.get("descriptionPlain", ""),
            "source": "AshbyHQ",
        })

    return True, matched_jobs


def get_jobs():
    """Fetch QA jobs concurrently from companies' AshbyHQ public posting APIs."""
    normalized_jobs = []
    successful_boards = 0

    with requests.Session() as session:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {
                executor.submit(_fetch_board, session, slug, name): slug
                for slug, name in ASHBY_COMPANIES.items()
            }

            for future in as_completed(futures):
                try:
                    is_ok, board_jobs = future.result()
                    if is_ok:
                        successful_boards += 1
                        normalized_jobs.extend(board_jobs)
                except (requests.RequestException, ValueError):
                    continue

    if successful_boards == 0:
        raise RuntimeError("All AshbyHQ board requests failed or returned 404")

    return normalized_jobs
