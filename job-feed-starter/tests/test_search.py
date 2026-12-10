from copy import deepcopy
from jobfeed.feed import load, search


SAMPLE_JOBS = [
    {"id": "1", "title": "Data Analyst", "company": "Acme", "city": "bangalore", "experience": "0-2 yrs"},
    {"id": "2", "title": "SENIOR DATA ANALYST", "company": "Acme", "city": "Bengaluru", "experience": "5+ years"},
    {"id": "3", "title": "Backend Engineer", "company": "Beta", "city": "Delhi", "experience": "1-3 years"},
    {"id": "4", "title": "Frontend Developer", "company": "Gamma", "city": "PUNE", "experience": "Fresher"},
    {"id": "5", "title": "Product Analyst", "company": "Delta", "city": "pune", "experience": "3-5 years"},
]


def test_search_defaults_to_fresher_only_and_normalizes_city():
    res = search(SAMPLE_JOBS)
    assert [j["id"] for j in res] == ["1", "3", "4"]
    assert [j["city"] for j in res] == ["Bengaluru", "New Delhi", "Pune"]


def test_search_fresher_only_false_includes_all_experience_levels():
    res = search(SAMPLE_JOBS, fresher_only=False)
    assert [j["id"] for j in res] == ["1", "2", "3", "4", "5"]
    assert [j["city"] for j in res] == ["Bengaluru", "Bengaluru", "New Delhi", "Pune", "Pune"]


def test_search_city_case_insensitive_and_aliases():
    bengaluru = search(SAMPLE_JOBS, city="Bangalore", fresher_only=False)
    assert [j["id"] for j in bengaluru] == ["1", "2"]
    assert all(j["city"] == "Bengaluru" for j in bengaluru)

    delhi = search(SAMPLE_JOBS, city="  new delhi ")
    assert [j["id"] for j in delhi] == ["3"]
    assert delhi[0]["city"] == "New Delhi"


def test_search_role_contains_case_insensitive():
    res = search(SAMPLE_JOBS, role_contains="ANALYST", fresher_only=False)
    assert [j["id"] for j in res] == ["1", "2", "5"]


def test_search_combined_city_and_role_filters():
    fresher_pune = search(SAMPLE_JOBS, city="Pune", role_contains="analyst", fresher_only=True)
    assert fresher_pune == []

    all_pune = search(SAMPLE_JOBS, city="Pune", role_contains="analyst", fresher_only=False)
    assert [j["id"] for j in all_pune] == ["5"]
    assert all_pune[0]["city"] == "Pune"


def test_search_does_not_mutate_input():
    snapshot = deepcopy(SAMPLE_JOBS)
    res = search(SAMPLE_JOBS, city="bangalore", role_contains="analyst", fresher_only=False)
    assert SAMPLE_JOBS == snapshot
    res[0]["city"] = "Changed"
    assert SAMPLE_JOBS == snapshot


def test_search_against_jobs_json():
    jobs = load()
    res = search(jobs, city="pune", role_contains="analyst", fresher_only=True)
    assert len(res) > 0
    assert all(j["city"] == "Pune" and "analyst" in j["title"].lower() for j in res)

