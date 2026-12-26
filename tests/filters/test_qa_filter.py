from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import pytest
from filters.qa_filter import _parse_date, filter_qa_jobs


@pytest.fixture
def job_factory():
    def _make_job(**overrides):
        job = {
            "title": "Manual QA Engineer",
            "company_name": "Acme Corp",
            "source": "RemoteOK",
            "location": "Remote",
            "date": datetime.now(timezone.utc).isoformat(),
            "description": "Manual testing of web and mobile applications.",
        }
        job.update(overrides)
        return job

    return _make_job


@pytest.mark.parametrize(
    "title",
    [
        "Manual QA",
        "Mobile Tester",
        "QA Engineer",
    ],
)
def test_filter_qa_jobs_accepts_valid_qa_roles(job_factory, title):
    job = job_factory(title=title)

    result = filter_qa_jobs([job])

    assert len(result) == 1
    assert result[0]["title"] == title


@pytest.mark.parametrize(
    "title",
    [
        "Python Developer",
        "QA Automation",
        "AQA",
        "SDET",
        "Manual/Automation QA",
        "QA Engineer (AQA)",
        "QA SDET",
    ],
)
def test_filter_qa_jobs_rejects_non_manual_roles(job_factory, title):
    job = job_factory(title=title)

    result = filter_qa_jobs([job])

    assert result == []


@pytest.mark.parametrize(
    "title",
    [
        "Embedded QA Engineer",
        "Firmware Test Engineer",
        "RF Test Engineer",
        "Hardware QA Specialist",
        "FPGA Test Engineer",
        "UAV Drone QA Engineer",
    ],
)
def test_filter_qa_jobs_rejects_hardware_and_embedded_roles(job_factory, title):
    job = job_factory(title=title)

    result = filter_qa_jobs([job])

    assert result == []


def test_filter_qa_jobs_accepts_14_days_old_job(job_factory):
    date_14_days_ago = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    job = job_factory(date=date_14_days_ago)

    result = filter_qa_jobs([job])

    assert len(result) == 1
    assert result[0]["days_old"] == 14


def test_filter_qa_jobs_rejects_15_days_old_job(job_factory):
    date_15_days_ago = (datetime.now(timezone.utc) - timedelta(days=15)).isoformat()
    job = job_factory(date=date_15_days_ago)

    result = filter_qa_jobs([job])

    assert result == []


@pytest.mark.parametrize("missing_date", [None, ""])
def test_filter_qa_jobs_accepts_job_without_date(job_factory, missing_date):
    job = job_factory(date=missing_date)

    result = filter_qa_jobs([job])

    assert len(result) == 1
    assert result[0]["days_old"] == 99


def test_parse_date_supports_rfc2822_format(job_factory):
    rfc_str = "Tue, 17 Nov 2026 10:00:00 +0000"
    assert _parse_date(rfc_str) == datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc)

    recent_rfc = format_datetime(datetime.now(timezone.utc) - timedelta(days=3))
    stale_rfc = format_datetime(datetime.now(timezone.utc) - timedelta(days=20))

    result = filter_qa_jobs([
        job_factory(title="Manual QA Recent RFC", date=recent_rfc),
        job_factory(title="Manual QA Stale RFC", date=stale_rfc),
    ])

    assert len(result) == 1
    assert result[0]["title"] == "Manual QA Recent RFC"
    assert result[0]["days_old"] == 3


def test_parse_date_supports_unix_timestamp_seconds_and_milliseconds(job_factory):
    target_dt = datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc)
    ts_seconds = int(target_dt.timestamp())
    ts_millis = ts_seconds * 1000

    assert _parse_date(str(ts_seconds)) == target_dt
    assert _parse_date(ts_seconds) == target_dt
    assert _parse_date(str(ts_millis)) == target_dt

    recent_ts = str(int((datetime.now(timezone.utc) - timedelta(days=2)).timestamp()))
    result = filter_qa_jobs([job_factory(date=recent_ts)])

    assert len(result) == 1
    assert result[0]["days_old"] == 2


@pytest.mark.parametrize("invalid_val", ["not-a-date", "2026-13-45", "invalid_timestamp"])
def test_filter_qa_jobs_handles_invalid_date_gracefully(job_factory, invalid_val):
    assert _parse_date(invalid_val) is None

    result = filter_qa_jobs([job_factory(date=invalid_val)])
    assert len(result) == 1
    assert result[0]["days_old"] == 99


def test_filter_qa_jobs_accepts_remote_location(job_factory):
    job = job_factory(location="Remote")

    result = filter_qa_jobs([job])

    assert len(result) == 1


@pytest.mark.parametrize(
    "blocked_location",
    [
        "Remote - US Only",
        "Remote, USA only",
        "Remote (United States only)",
        "Remote - Canada only",
        "Remote, LATAM only",
        "Remote (Outside Ukraine)",
    ],
)
def test_filter_qa_jobs_rejects_blocked_locations_for_international_sources(
    job_factory, blocked_location
):
    job = job_factory(source="RemoteOK", location=blocked_location)

    result = filter_qa_jobs([job])

    assert result == []


def test_filter_qa_jobs_blocked_location_in_description_respects_broad_positive(job_factory):
    narrow_remote = job_factory(
        source="RemoteOK",
        location="Remote",
        description="Must be legally authorized to work in the United States.",
    )
    worldwide_remote = job_factory(
        source="RemoteOK",
        location="Worldwide",
        description="Distributed team with hubs in the United States and Europe.",
    )

    result = filter_qa_jobs([narrow_remote, worldwide_remote])

    assert len(result) == 1
    assert result[0]["location"] == "Worldwide"


def test_filter_qa_jobs_sets_priority_flag_and_sorts_results(job_factory):
    now = datetime.now(timezone.utc)

    regular_fresh = job_factory(
        title="QA Engineer",
        description="Web application quality assurance.",
        date=(now - timedelta(days=1)).isoformat(),
    )
    regular_older = job_factory(
        title="Software Tester",
        description="API and web testing.",
        date=(now - timedelta(days=5)).isoformat(),
    )
    priority_older = job_factory(
        title="Mobile QA Engineer",
        description="iOS and Android testing.",
        date=(now - timedelta(days=4)).isoformat(),
    )
    priority_fresh = job_factory(
        title="Manual QA Specialist",
        description="Functional regression testing.",
        date=(now - timedelta(days=1)).isoformat(),
    )

    result = filter_qa_jobs([regular_fresh, regular_older, priority_older, priority_fresh])

    assert [j["title"] for j in result] == [
        "Manual QA Specialist",
        "Mobile QA Engineer",
        "QA Engineer",
        "Software Tester",
    ]
    assert [j["is_priority"] for j in result] == [True, True, False, False]


@pytest.mark.parametrize("source", ["RemoteOK", "Djinni"])
@pytest.mark.parametrize(
    "location",
    [
        "Office Only",
        "Lviv only",
        "Warsaw only",
    ],
)
def test_filter_qa_jobs_rejects_office_and_city_only_locations(job_factory, source, location):
    job = job_factory(source=source, location=location)

    result = filter_qa_jobs([job])

    assert result == []


def test_filter_qa_jobs_accepts_warsaw_without_remote_for_djinni(job_factory):
    job = job_factory(source="Djinni", location="Warsaw")

    result = filter_qa_jobs([job])

    assert len(result) == 1


@pytest.mark.parametrize("source", ["DOU", "RemoteOK"])
def test_filter_qa_jobs_rejects_warsaw_without_remote_for_dou_and_remoteok(job_factory, source):
    job = job_factory(source=source, location="Warsaw")

    result = filter_qa_jobs([job])

    assert result == []


def test_filter_qa_jobs_rejects_strict_office_marker_in_description(job_factory):
    job = job_factory(
        location="Remote",
        description="Great QA opportunity, office only after probation.",
    )

    result = filter_qa_jobs([job])

    assert result == []


@pytest.mark.parametrize(
    ("date_str", "expected_month", "expected_day"),
    [
        ("15 січня", 1, 15),
        ("15 лютого", 2, 15),
        ("15 березня", 3, 15),
        ("15 квітня", 4, 15),
        ("15 травня", 5, 15),
        ("15 червня", 6, 15),
        ("15 липня", 7, 15),
        ("15 серпня", 8, 15),
        ("15 вересня", 9, 15),
        ("15 жовтня", 10, 15),
        ("15 листопада", 11, 15),
        ("24 грудня", 12, 24),
    ],
)
def test_parse_date_supports_all_ukrainian_genitive_months(date_str, expected_month, expected_day):
    ref_now = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)
    parsed = _parse_date(date_str, now=ref_now)

    assert parsed == datetime(2026, expected_month, expected_day, tzinfo=timezone.utc)


def test_parse_date_supports_ukrainian_explicit_year_and_relative_labels():
    ref_now = datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc)

    assert _parse_date("24 грудня 2025", now=ref_now) == datetime(2025, 12, 24, tzinfo=timezone.utc)
    assert _parse_date("сьогодні", now=ref_now) == datetime(2026, 12, 25, tzinfo=timezone.utc)
    assert _parse_date("вчора", now=ref_now) == datetime(2026, 12, 24, tzinfo=timezone.utc)


def test_parse_date_handles_ukrainian_year_rollover_from_december_to_january():
    ref_now = datetime(2027, 1, 5, 12, 0, tzinfo=timezone.utc)
    parsed = _parse_date("24 грудня", now=ref_now)

    assert parsed == datetime(2026, 12, 24, tzinfo=timezone.utc)


@pytest.mark.parametrize("invalid_date", ["", "unknown", "32 грудня", "24 грудень"])
def test_parse_date_returns_none_for_unrecognized_or_invalid_dates(invalid_date):
    ref_now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)

    assert _parse_date(invalid_date, now=ref_now) is None
