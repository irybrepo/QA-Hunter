import pytest
from filters.deduplicate import remove_duplicates


@pytest.fixture
def sample_jobs():
    return [
        {
            "id": 1,
            "title": "Manual QA Engineer",
            "company_name": "Acme Corp",
        },
        {
            "id": 2,
            "title": "manual qa engineer",
            "company_name": "ACME CORP",
        },
        {
            "id": 3,
            "title": "Manual QA Engineer",
            "company_name": "Beta Tech",
        },
        {
            "id": 4,
            "title": "Mobile QA Tester",
            "company_name": "Acme Corp",
        },
    ]


def test_remove_duplicates_case_insensitive(sample_jobs):
    result = remove_duplicates(sample_jobs)

    assert len(result) == 3
    assert result[0]["id"] == 1
    assert result[1]["company_name"] == "Beta Tech"
    assert result[2]["title"] == "Mobile QA Tester"


def test_remove_duplicates_keeps_same_title_different_companies():
    jobs = [
        {"title": "QA Engineer", "company_name": "Alpha Inc"},
        {"title": "QA Engineer", "company_name": "Gamma LLC"},
    ]

    result = remove_duplicates(jobs)

    assert len(result) == 2


def test_remove_duplicates_empty_list():
    assert remove_duplicates([]) == []
