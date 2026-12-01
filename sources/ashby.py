import requests
from config import HEADERS

ASHBY_COMPANIES = [
    "linear", "notion", "vercel", "elevenlabs", "perplexity",
    "replit", "supabase", "posthog", "raycast", "deel",
    "remote", "automattic", "sentry", "miro", "ramp",
    "vanta", "brex", "mercury", "rippling", "gusto",
    "airtable", "figma", "canva", "duolingo", "grammarly",
    "intercom", "zendesk", "hubspot", "webflow", "framer",
    "loom", "calendly", "typeform", "clickup", "asana",
    "monday", "smartsheet", "contentful", "sanity", "algolia",
    "pinecone", "scale", "huggingface", "anthropic", "cohere"
]

QA_KEYWORDS = ("qa", "quality", "sdet", "test", "automation", "qe", "aqa")


def get_jobs():
    """Fetch QA jobs directly from companies' AshbyHQ public APIs."""
    normalized_jobs = []

    for company in ASHBY_COMPANIES:
        url = f"https://ashbyhq.com{company}"
        try:
            response = requests.get(url, headers=HEADERS, timeout=10)
            if response.status_code != 200:
                continue
            jobs = response.json().get("jobs", [])
        except requests.RequestException:
            continue

        for job in jobs:
            title = job.get("title", "").strip()
            if any(kw in title.lower() for kw in QA_KEYWORDS):
                loc = job.get("location", "Remote")
                if job.get("isRemote"):
                    loc = f"Remote ({loc})"

                normalized_jobs.append({
                    "title": title,
                    "company_name": company.capitalize(),
                    "location": loc,
                    "url": job.get("jobUrl", ""),
                    "date": job.get("publishedAt", ""),
                    "description": job.get("descriptionPlain", ""),
                    "source": "AshbyHQ"
                })

    return normalized_jobs
