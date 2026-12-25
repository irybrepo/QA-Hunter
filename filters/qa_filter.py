import html
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
from config import (
    MAX_DAYS_OLD,
    QA_KEYWORDS,
    EXCLUDE_TITLE_KEYWORDS,
    BLOCKED_LOCATIONS,
    PRIORITY_KEYWORDS,
    UA_NATIVE_SOURCES
)

REMOTE_POSITIVE_MARKERS = [
    "remote", "worldwide", "anywhere", "work from home",
    "wfh", "distributed", "global", "ukraine", "emea", "europe",
    "cet", "eet", "gmt"
]

UA_REMOTE_MARKERS = [
    "remote", "віддалено", "дистанційно", "удаленно",
    "віддалена робота", "удаленная работа", "work from home", "wfh"
]

NON_REMOTE_MARKERS = [
    "on-site", "onsite", "in-office", "office-first",
    "office based", "office-based", "office only", "office work",
    "lviv only", "kyiv only", "warsaw only", "krakow only", "wroclaw only",
    "в офісі", "в офисе", "робота в офісі", "работа в офисе",
    "офісний формат", "офисный формат"
]

STRICT_OFFICE_DESC_MARKERS = [
    "office only", "in-office only", "тільки в офісі", "только в офисе",
    "без можливості віддаленої роботи", "без возможности удаленной работы"
]

HARDWARE_EXCLUDE_KEYWORDS = [
    "embedded", "firmware", "rf test", "rf engineer", "hardware",
    "fpga", "silicon", "pcb", "uav", "drone", "fpv", "avionics", "hil"
]

STRICT_REMOTE_REQUIRED_SOURCES = {"Robota.ua", "DOU"}

UA_GENITIVE_MONTHS = {
    "січня": 1,
    "лютого": 2,
    "березня": 3,
    "квітня": 4,
    "травня": 5,
    "червня": 6,
    "липня": 7,
    "серпня": 8,
    "вересня": 9,
    "жовтня": 10,
    "листопада": 11,
    "грудня": 12,
}

UA_DATE_RE = re.compile(r"^(\d{1,2})\s+([а-яіїєґ]+)(?:\s+(\d{4}))?$", re.IGNORECASE)


KYIV_TZ = ZoneInfo("Europe/Kyiv")


def _parse_ukrainian_date(date_str, reference_now):
    lowered = " ".join(date_str.lower().split())
    kyiv_now = reference_now.astimezone(KYIV_TZ)
    today_utc = datetime(kyiv_now.year, kyiv_now.month, kyiv_now.day, tzinfo=timezone.utc)

    if lowered == "сьогодні":
        return today_utc
    if lowered == "вчора":
        return today_utc - timedelta(days=1)

    match = UA_DATE_RE.match(lowered)
    if not match:
        return None

    day = int(match.group(1))
    month = UA_GENITIVE_MONTHS.get(match.group(2))
    if month is None:
        return None

    explicit_year = match.group(3)
    year = int(explicit_year) if explicit_year else kyiv_now.year

    try:
        parsed = datetime(year, month, day, tzinfo=timezone.utc)
    except ValueError:
        return None

    # Handle year rollover when year is omitted (e.g., "24 грудня" evaluated in January)
    if not explicit_year and (parsed.date() - kyiv_now.date()).days > 1:
        try:
            parsed = datetime(year - 1, month, day, tzinfo=timezone.utc)
        except ValueError:
            return None

    return parsed


def _parse_date(date_val, now=None):
    if not date_val:
        return None

    date_str = str(date_val).strip()
    reference_now = now or datetime.now(timezone.utc)

    # 1. Unix timestamp (seconds or milliseconds)
    if date_str.isdigit():
        ts = int(date_str)
        if ts > 1e11:
            ts = ts / 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc)

    # 2. ISO 8601 format (e.g., 2026-11-13T08:00:21+00:00)
    try:
        clean_iso = date_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        pass

    # 3. RFC 2822 RSS format (e.g., Tue, 17 Nov 2026 10:00:00 +0000)
    try:
        dt = parsedate_to_datetime(date_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        pass

    # 4. Localized Ukrainian dates (e.g., "24 грудня", "24 грудня 2025", "сьогодні", "вчора")
    return _parse_ukrainian_date(date_str, reference_now)


def _is_qa_title(title_lower):
    all_excluded = list(EXCLUDE_TITLE_KEYWORDS) + HARDWARE_EXCLUDE_KEYWORDS
    for bad in all_excluded:
        pattern = r"\b" + re.escape(bad.lower()) + r"\b"
        if re.search(pattern, title_lower):
            return False

    for kw in QA_KEYWORDS:
        pattern = r"\b" + re.escape(kw.lower()) + r"\b"
        if re.search(pattern, title_lower):
            return True
    return False


def _is_ua_remote_accessible(job):
    source = job.get("source", "")
    title_lower = (job.get("title") or "").lower()
    location = (job.get("location") or job.get("candidate_required_location") or "").lower()
    description = (job.get("description") or "").lower()
    header_text = f"{title_lower} {location}"
    full_text = f"{header_text} {description}"

    # 1. Always reject strict office-only markers in description or header
    if any(marker in full_text for marker in STRICT_OFFICE_DESC_MARKERS):
        return False

    # 2. Reject explicit office-only or city-locked roles unless remote is also explicitly stated
    has_explicit_remote = any(rm in header_text for rm in UA_REMOTE_MARKERS)
    if not has_explicit_remote and any(marker in header_text for marker in NON_REMOTE_MARKERS):
        return False

    # 3. Specific handling for Ukrainian job boards
    if source in UA_NATIVE_SOURCES:
        if source in STRICT_REMOTE_REQUIRED_SOURCES:
            return any(rm in full_text for rm in UA_REMOTE_MARKERS)
        return True

    # 4. Require explicit remote/worldwide/regional indicator in title or location for international boards
    has_remote_marker = any(marker in header_text for marker in REMOTE_POSITIVE_MARKERS)
    if not has_remote_marker:
        return False

    # 5. Check strict country/region blocks
    broad_positive = any(m in location for m in ["ukraine", "worldwide", "anywhere", "emea", "europe", "global"])
    combined_text = f"{location} {description}"

    for blocked in BLOCKED_LOCATIONS:
        if blocked in location:
            return False
        if not broad_positive and blocked in combined_text:
            return False

    return True


def filter_qa_jobs(jobs):
    """Filter and prioritize Remote Manual QA jobs accessible from Ukraine within MAX_DAYS_OLD."""
    now = datetime.now(timezone.utc)
    filtered_jobs = []

    for job in jobs:
        title = html.unescape(job.get("title", "")).strip()
        company = html.unescape(job.get("company_name", "")).strip()
        job["title"] = title
        job["company_name"] = company
        title_lower = title.lower()

        if not _is_qa_title(title_lower):
            continue

        dt = _parse_date(job.get("date"), now=now)
        if dt is not None:
            days_old = (now - dt).days
            if days_old > MAX_DAYS_OLD or days_old < -1:
                continue
            job["days_old"] = max(0, days_old)
        else:
            job["days_old"] = 99

        if not _is_ua_remote_accessible(job):
            continue

        desc_lower = (job.get("description") or "").lower()
        is_priority = any(pk in title_lower or pk in desc_lower for pk in PRIORITY_KEYWORDS)
        job["is_priority"] = is_priority

        filtered_jobs.append(job)

    filtered_jobs.sort(key=lambda j: (not j.get("is_priority", False), j.get("days_old", 99)))
    return filtered_jobs
