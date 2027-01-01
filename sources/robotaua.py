import platform
import sys

REMOTE_KEYWORDS = (
    "remote", "віддален", "дистанційн", "удаленн", "work from home", "wfh"
)


def _is_unsupported_macos():
    """Return True on macOS versions older than 13.5 where Playwright driver fails."""
    if sys.platform != "darwin":
        return False
    ver_str = platform.mac_ver()[0]
    if not ver_str:
        return False
    parts = [int(x) for x in ver_str.split(".") if x.isdigit()]
    major = parts[0] if len(parts) > 0 else 0
    minor = parts[1] if len(parts) > 1 else 0
    return (major, minor) < (13, 5)


def _is_remote_text(text):
    """Verify whether text explicitly indicates remote work."""
    text_lower = (text or "").lower()
    return any(kw in text_lower for kw in REMOTE_KEYWORDS)


def _extract_from_api_payload(data, web_base, seen_urls, normalized_jobs):
    """Extract remote vacancies from intercepted Robota.ua GraphQL/REST JSON responses."""
    if not isinstance(data, dict):
        return

    items = (
        data.get("data", {})
        .get("publishedVacancies", {})
        .get("items")
    )
    if not isinstance(items, list):
        items = data.get("documents")

    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue
        vac_id = item.get("id")
        if not vac_id:
            continue

        title = (item.get("title") or item.get("name") or "").strip()
        desc = (item.get("description") or item.get("shortDescription") or "").strip()
        schedules = item.get("schedules") or []
        badges = item.get("badges") or []

        is_remote = item.get("isRemote") is True or item.get("remote") is True
        if not is_remote:
            for s in schedules:
                s_id = str(s.get("id", "")) if isinstance(s, dict) else str(s)
                s_name = str(s.get("name", "")) if isinstance(s, dict) else str(s)
                if s_id == "3" or _is_remote_text(s_name):
                    is_remote = True
                    break
        if not is_remote:
            for b in badges:
                b_name = str(b.get("name", "")) if isinstance(b, dict) else str(b)
                if _is_remote_text(b_name):
                    is_remote = True
                    break
        if not is_remote and not _is_remote_text(f"{title} {desc}"):
            continue

        company_obj = item.get("company") if isinstance(item.get("company"), dict) else {}
        company_name = (
            company_obj.get("name")
            or item.get("companyName")
            or "Robota.ua Employer"
        ).strip()
        company_id = company_obj.get("id") or item.get("companyId") or 0

        city_obj = item.get("city") if isinstance(item.get("city"), dict) else {}
        city_name = (city_obj.get("name") or item.get("cityName") or "Ukraine").strip()

        full_url = f"{web_base}/company{company_id}/vacancy{vac_id}"
        if full_url in seen_urls:
            continue

        seen_urls.add(full_url)
        normalized_jobs.append({
            "title": title,
            "company_name": company_name,
            "location": f"{city_name} (Remote)",
            "url": full_url,
            "date": item.get("sortDate") or item.get("date") or "",
            "description": desc,
            "source": "Robota.ua",
        })


def get_jobs():
    """Fetch and normalize remote QA jobs from Robota.ua via Stealth Playwright."""
    if _is_unsupported_macos():
        print("[SKIP] Robota.ua: Playwright driver requires macOS 13.5+ (runs in CI)")
        return []

    from playwright.sync_api import sync_playwright

    try:
        from playwright_stealth import Stealth
    except ImportError:
        Stealth = None

    web_base = "https://" + "robota.ua"
    search_url = f"{web_base}/zapros/qa/ukraine?scheduleIds=3"
    normalized_jobs = []
    seen_urls = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            locale="uk-UA",
            viewport={"width": 1366, "height": 900},
        )
        page = context.new_page()

        if Stealth is not None:
            Stealth().apply_stealth_sync(page)
        else:
            page.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
            )

        def handle_response(response):
            if "robota.ua" not in response.url or response.status != 200:
                return
            if "application/json" not in response.headers.get("content-type", ""):
                return
            try:
                _extract_from_api_payload(response.json(), web_base, seen_urls, normalized_jobs)
            except Exception:
                pass

        def block_heavy_assets(route):
            if route.request.resource_type in {"image", "media", "font", "stylesheet"}:
                route.abort()
            else:
                route.continue_()

        page.route("**/*", block_heavy_assets)
        page.on("response", handle_response)

        page.goto(search_url, wait_until="domcontentloaded", timeout=15000)

        for _ in range(12):
            page.wait_for_timeout(1000)
            if normalized_jobs or page.locator("a[href*='/vacancy']").count() > 0:
                break

        if not normalized_jobs:
            cards = page.locator("alliance-vacancy-card-desktop, [class*='vacancy-card']").all()
            if not cards:
                cards = page.locator("a[href*='/vacancy']").all()

            for card in cards:
                card_text = card.inner_text().strip()
                if not card_text or not _is_remote_text(card_text):
                    continue

                link_el = (
                    card.locator("a[href*='/vacancy']").first
                    if card.locator("a[href*='/vacancy']").count() > 0
                    else card
                )
                href = link_el.get_attribute("href") or ""
                if not href:
                    continue

                full_url = href if href.startswith("http") else f"{web_base}{href}"
                full_url = full_url.split("?")[0]
                if full_url in seen_urls:
                    continue

                lines = [line.strip() for line in card_text.splitlines() if line.strip()]
                title = lines[0] if lines else "QA Engineer"
                company = lines[1] if len(lines) > 1 else "Robota.ua Employer"
                location = next(
                    (line for line in lines if _is_remote_text(line)),
                    "Ukraine (Remote)",
                )

                seen_urls.add(full_url)
                normalized_jobs.append({
                    "title": title,
                    "company_name": company,
                    "location": location,
                    "url": full_url,
                    "date": "",
                    "description": " | ".join(lines[:5]),
                    "source": "Robota.ua",
                })

        browser.close()

    return normalized_jobs
