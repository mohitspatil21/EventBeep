"""FastAPI service exposing the fresher job feed search API."""

import json
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from jobfeed.feed import dedupe, load, search

DATA_PATH = Path(__file__).resolve().parent / "data" / "jobs.json"


class Job(BaseModel):
    """Normalized job posting returned by the API."""

    model_config = ConfigDict(extra="allow")

    id: str | None = Field(default=None, description="Unique job identifier.")
    title: str = Field(..., description="Job title.")
    company: str = Field(..., description="Hiring company name.")
    city: str = Field(..., description="Normalized city name.")
    experience: str = Field(..., description="Required experience description.")
    posted_on: str | None = Field(default=None, description="Posting date in YYYY-MM-DD format.")
    url: str | None = Field(default=None, description="Original job posting URL.")


class HealthResponse(BaseModel):
    """Service health check payload."""

    status: str = Field(..., description="Service health status ('ok' or 'error').")
    jobs_loaded: int | None = Field(default=None, description="Number of valid jobs loaded.")
    detail: str | None = Field(default=None, description="Optional diagnostic detail.")


class ErrorResponse(BaseModel):
    """Standard error payload."""

    detail: str = Field(..., description="Human-readable error message.")


def _is_valid_job_record(record: Any) -> bool:
    """Return True if record is a dict containing required string fields."""
    if not isinstance(record, dict):
        return False
    return all(isinstance(record.get(k), str) for k in ("company", "title", "city", "experience"))


def load_jobs_safely(path: Path = DATA_PATH) -> list[dict[str, Any]]:
    """Load and validate job records from disk, raising HTTP 503 on data failure."""
    try:
        raw = load(str(path))
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job dataset file is missing.",
        ) from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job dataset contains invalid JSON.",
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to read job dataset.",
        ) from exc

    if not isinstance(raw, list):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job dataset must be a JSON array of job objects.",
        )

    return [item for item in raw if _is_valid_job_record(item)]


def get_jobs() -> list[dict[str, Any]]:
    """FastAPI dependency providing validated jobs from DATA_PATH."""
    return load_jobs_safely(DATA_PATH)


app = FastAPI(
    title="Job Feed API",
    description=(
        "REST API for searching and filtering job postings from data/jobs.json. "
        "Reuses jobfeed.feed normalization, deduplication, and fresher-eligibility rules."
    ),
    version="1.0.0",
)


@app.get(
    "/health",
    response_model=HealthResponse,
    responses={
        status.HTTP_200_OK: {"description": "Service and dataset are healthy."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": HealthResponse,
            "description": "Job dataset is missing or unreadable.",
        },
    },
    summary="Health check",
    tags=["system"],
)
def health() -> HealthResponse | JSONResponse:
    """Verify the service is running and the job dataset can be loaded."""
    try:
        jobs = load_jobs_safely(DATA_PATH)
    except HTTPException as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content=HealthResponse(status="error", detail=str(exc.detail)).model_dump(),
        )
    return HealthResponse(status="ok", jobs_loaded=len(jobs))


@app.get(
    "/jobs",
    response_model=list[Job],
    responses={
        status.HTTP_200_OK: {"description": "Matching job postings sorted newest first."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Invalid query parameter value."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Job dataset is missing, unreadable, or invalid.",
        },
    },
    summary="Search job postings",
    tags=["jobs"],
)
def list_jobs(
    city: str | None = Query(
        default=None,
        description="Optional city filter (case-insensitive; supports aliases such as Bangalore, Delhi, Gurgaon, Navi Mumbai).",
    ),
    q: str | None = Query(
        default=None,
        description="Optional case-insensitive substring query matched against job titles.",
    ),
    fresher_only: bool = Query(
        default=True,
        description="When true, return only fresher-eligible jobs (0-1 min years, Fresher, Internship).",
    ),
    jobs: list[dict[str, Any]] = Depends(get_jobs),
) -> list[dict[str, Any]]:
    """Search jobs via jobfeed.feed.search and return deduplicated matches newest first."""
    results = search(dedupe(jobs), city=city, role_contains=q, fresher_only=fresher_only)
    return sorted(results, key=lambda j: str(j.get("posted_on") or ""), reverse=True)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
