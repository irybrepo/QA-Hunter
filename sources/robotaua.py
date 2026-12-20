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


def _is_remote_card(card_text):
    """Verify whether a Robota.ua vacancy card explicitly indicates remote work."""
    text_lower = card_text.lower()
    return any(kw in text_lower for kw in REMOTE_KEYWORDS)


def get_jobs():
    """Fetch and normalize remote QA jobs from Robota.ua via Playwright."""
    if _is_unsupported_macos():
        print("[SKIP] Robota.ua: Playwright driver requires macOS 13.5+ (runs in CI)")
        return []

    from playwright.sync_api import sync_playwright

    web_base = "https://" + "robota.ua"
    search_url = f"{web_base}/zapros/qa/ukraine?scheduleIds=3"
    normalized_jobs = []
    seen_urls = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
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
        page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )

        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector("a[href*='/vacancy']", timeout=25000)

        cards = page.locator("alliance-vacancy-card-desktop, [class*='vacancy-card']").all()
        if not cards:
            cards = page.locator("a[href*='/vacancy']").all()

        for card in cards:
            card_text = card.inner_text().strip()
            if not card_text or not _is_remote_card(card_text):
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
                (line for line in lines if any(kw in line.lower() for kw in REMOTE_KEYWORDS)),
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
