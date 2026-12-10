# Notes

- **What broke:** `normalize_city` missed capitalized aliases (`Bangalore`), `min_years` returned the highest number (`nums[-1]`) dropping `"0-2 yrs"` / `"1-3 years"`, and `dedupe` used case-sensitive keys without city-alias normalization.
- **Fixes:** Updated `jobfeed/feed.py` (`load` CWD-independent UTF-8 path, lowercase `CITY_ALIASES` lookup, `min(...)` in `min_years`, and stripped lowercase `(company, title, normalize_city(city))` keys in `dedupe` without mutating inputs).
- **Backend added:** Implemented `search(jobs, city=None, role_contains=None, fresher_only=True)` in `jobfeed/feed.py`, FastAPI `GET /jobs` (`city`, `q`, `fresher_only`, newest-first `posted_on` sort, `503` on bad data) and `GET /health` in `main.py`, `requirements.txt`, and `render.yaml`.
- **Skipped / discarded:** Omitted the `ISSUE.md` frontend page, avoided URL-only dedupe (so distinct roles cannot collide on shared URLs), and left `fresher_feed` dedupe-before-filter ordering and `tests/test_feed.py` unchanged.
- **Testing:** `pytest -q` passed all 24 tests (`tests/test_feed.py`, `tests/test_search.py`, `tests/test_api.py`), and local `uvicorn` verified `/health` and `/jobs?city=Pune&q=analyst`.
- **Deployment:** Deploying on Render at https://eventbeep.onrender.com/ (via `render.yaml` and `uvicorn main:app --host 0.0.0.0 --port $PORT`; live URL check timed out while deploying/waking).
