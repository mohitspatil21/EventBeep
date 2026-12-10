# Notes

- **What broke:** `normalize_city` missed capitalized aliases (`Bangalore`), `min_years` returned the highest number (`nums[-1]`) dropping `"0-2 yrs"` / `"1-3 years"`, and `dedupe` used case-sensitive keys without city-alias normalization.
- **Fixes:** Updated `jobfeed/feed.py` to lowercase `CITY_ALIASES` lookups, take `min(...)` in `min_years`, and key `dedupe` on stripped lowercase `(company, title, normalize_city(city))` without mutating inputs.
- **Backend added:** Implemented `search(jobs, city=None, role_contains=None, fresher_only=True)` in `jobfeed/feed.py`, FastAPI endpoints `GET /jobs` (`city`, `q`, `fresher_only`, newest-first `posted_on` sort, graceful `503` handling) and `GET /health` in `main.py`, plus `requirements.txt`.
- **Skipped / discarded:** Omitted the `ISSUE.md` frontend page, avoided URL-only dedupe (so distinct roles cannot collide on shared URLs), and left `fresher_feed` dedupe-before-filter ordering and `tests/test_feed.py` unchanged.
- **Testing:** `pytest -v` passed all 24 tests (`3` in `tests/test_feed.py`, `7` in `tests/test_search.py`, `14` in `tests/test_api.py` via FastAPI `TestClient` with local sockets; live `uvicorn` server not run).
- **Deployment:** Not deployed; prepared for local development only.

