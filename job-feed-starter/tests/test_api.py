from copy import deepcopy
import json
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient

import main
from jobfeed.feed import dedupe, is_fresher, load, search


client = TestClient(main.app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["jobs_loaded"] == 325


def test_get_jobs_without_filters_and_newest_first():
    resp = client.get("/jobs")
    assert resp.status_code == 200
    data = resp.json()
    expected = search(dedupe(load()), fresher_only=True)
    assert len(data) == len(expected) == 164
    dates = [item["posted_on"] for item in data]
    assert dates == sorted(dates, reverse=True)


def test_get_jobs_city_filter():
    resp = client.get("/jobs", params={"city": "Mumbai"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 30
    assert all(j["city"] == "Mumbai" for j in data)


def test_get_jobs_role_search():
    resp = client.get("/jobs", params={"q": "developer"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) > 0
    assert all("developer" in j["title"].lower() for j in data)


def test_get_jobs_combined_city_and_role():
    resp = client.get("/jobs", params={"city": "Pune", "q": "analyst"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert all(j["city"] == "Pune" and "analyst" in j["title"].lower() for j in data)


def test_get_jobs_fresher_only_true():
    resp = client.get("/jobs", params={"fresher_only": "true"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 164
    assert all(is_fresher(j) for j in data)


def test_get_jobs_fresher_only_false():
    resp = client.get("/jobs", params={"fresher_only": "false"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 231
    dates = [item["posted_on"] for item in data]
    assert dates == sorted(dates, reverse=True)


def test_get_jobs_case_insensitive_city_and_aliases():
    for variant in ("bangalore", "Bangalore", "BENGALURU"):
        resp = client.get("/jobs", params={"city": variant})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 23
        assert all(j["city"] == "Bengaluru" for j in data)

    resp_pune = client.get("/jobs", params={"city": "pUnE"})
    assert resp_pune.status_code == 200
    assert len(resp_pune.json()) == 26
    assert all(j["city"] == "Pune" for j in resp_pune.json())


def test_get_jobs_empty_search_results():
    resp_city = client.get("/jobs", params={"city": "Atlantis"})
    assert resp_city.status_code == 200
    assert resp_city.json() == []

    resp_role = client.get("/jobs", params={"q": "nonexistent_role_xyz"})
    assert resp_role.status_code == 200
    assert resp_role.json() == []


def test_get_jobs_does_not_mutate_input_data():
    sample = load()
    snapshot = deepcopy(sample)
    main.app.dependency_overrides[main.get_jobs] = lambda: sample
    try:
        resp = client.get("/jobs", params={"city": "bangalore", "q": "developer", "fresher_only": "false"})
        assert resp.status_code == 200
        assert sample == snapshot
    finally:
        main.app.dependency_overrides.clear()


def test_get_jobs_invalid_fresher_only_returns_422():
    resp = client.get("/jobs", params={"fresher_only": "not_a_bool"})
    assert resp.status_code == 422


def test_missing_dataset_returns_503():
    orig_path = main.DATA_PATH
    try:
        with tempfile.TemporaryDirectory() as d:
            main.DATA_PATH = Path(d) / "missing.json"
            health_resp = client.get("/health")
            assert health_resp.status_code == 503
            assert health_resp.json()["status"] == "error"

            jobs_resp = client.get("/jobs")
            assert jobs_resp.status_code == 503
            assert "missing" in jobs_resp.json()["detail"].lower()
    finally:
        main.DATA_PATH = orig_path


def test_invalid_json_dataset_returns_503():
    orig_path = main.DATA_PATH
    try:
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.json"
            bad.write_text("{not valid json", encoding="utf-8")
            main.DATA_PATH = bad
            resp = client.get("/jobs")
            assert resp.status_code == 503
            assert "invalid json" in resp.json()["detail"].lower()
    finally:
        main.DATA_PATH = orig_path


def test_skips_malformed_job_records():
    orig_path = main.DATA_PATH
    try:
        with tempfile.TemporaryDirectory() as d:
            mixed = Path(d) / "mixed.json"
            payload = [
                "not-a-dict",
                {"title": "Missing city"},
                {
                    "id": "J999",
                    "title": "Data Analyst",
                    "company": "Acme",
                    "city": "bangalore",
                    "experience": "Fresher",
                    "posted_on": "2026-11-30",
                    "url": "https://jobs.example.com/999",
                },
            ]
            mixed.write_text(json.dumps(payload), encoding="utf-8")
            main.DATA_PATH = mixed
            resp = client.get("/jobs")
            assert resp.status_code == 200
            data = resp.json()
            assert len(data) == 1
            assert data[0]["id"] == "J999"
            assert data[0]["city"] == "Bengaluru"
    finally:
        main.DATA_PATH = orig_path
