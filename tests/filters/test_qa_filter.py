from datetime import datetime, timedelta, timezone
import pytest
from filters.qa_filter import filter_qa_jobs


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
