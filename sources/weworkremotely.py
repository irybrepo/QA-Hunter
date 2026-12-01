import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import requests

RSS_FEEDS = [
    "https://weworkremotely.com",
    "https://weworkremotely.com",
    "https://weworkremotely.com",
    "https://weworkremotely.com",
    "https://weworkremotely.com",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}


def get_jobs() -> list[dict]:
    jobs = []
    seen_urls = set()

    for feed_url in RSS_FEEDS:
        try:
            resp = requests.get(feed_url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)

            for item in root.findall("./channel/item"):
                link = (item.findtext("link") or "").strip()
                if not link or link in seen_urls:
                    continue
                seen_urls.add(link)

                raw_title = (item.findtext("title") or "").strip()
                if ":" in raw_title:
                    company, title = [part.strip() for part in raw_title.split(":", 1)]
                else:
                    company, title = "We Work Remotely", raw_title

                region = (item.findtext("region") or "").strip()
                location = f"Remote ({region})" if region else "Remote"

                pub_date_raw = item.findtext("pubDate")
                published_at = datetime.now(timezone.utc).isoformat()
                if pub_date_raw:
                    try:
                        published_at = parsedate_to_datetime(pub_date_raw).isoformat()
                    except Exception:
                        pass

                jobs.append({
                    "title": title,
                    "company_name": company,
                    "url": link,
                    "location": location,
                    "description": item.findtext("description") or "",
                    "date": published_at,
                    "source": "We Work Remotely",
                })
        except Exception as e:
            print(f"[WARN] WWR feed error ({feed_url}): {e}")

    return jobs
