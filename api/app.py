"""Expose aggregate counts without accepting SQL, patient keys or database paths."""

from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from normalization.normalize import DATABASE
from .dashboard import mount_dashboard

from privacy.access import CountService, MIN_PATIENTS
from research.cohort import CHALLENGE


class Filters(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False,
        json_schema_extra={"examples": [CHALLENGE]},
    )
    diagnosis: str | None = Field(None, description="SNOMED code, any diagnosis date.")
    ingredient: str | None = Field(None, description="Generic ingredient such as metformin.")
    min_age_at_first_use: int | None = Field(None, ge=0, le=150, description="Requires an ingredient.")
    lab_code: str | None = Field(None, description="Numeric lab code. Supply lab_above too.")
    lab_above: float | None = Field(None, description="Strict lower bound in the lab's normalized unit.")
    lab_after_first_use: bool | None = Field(
        None, description="Require a later calendar day. Supply both ingredient and lab filters."
    )


class Count(BaseModel):
    status: Literal["ok"]
    count: int = Field(ge=MIN_PATIENTS, strict=True)


class Refusal(BaseModel):
    status: Literal["suppressed", "invalid_request", "unavailable"]


ERRORS = {
    403: {"model": Refusal, "description": "The result is below the reporting threshold."},
    422: {"model": Refusal, "description": "The supplied filters are invalid."},
    503: {"model": Refusal, "description": "The normalized database is unavailable."},
}


def refuse(status):
    code = {"suppressed": 403, "invalid_request": 422, "unavailable": 503}[status]
    return JSONResponse({"status": status}, status_code=code)


def create_app(service=None, *, database=DATABASE):
    counts = CountService(database) if service is None else service
    api = FastAPI(
        title="Mini Clinical Data Platform",
        description=f"Count distinct patients. Results below {MIN_PATIENTS} are withheld. "
                    "Omit unused filters. Send filters as a JSON object only.",
        redoc_url=None, redirect_slashes=False,
    )

    @api.middleware("http")
    async def protect_response(request: Request, call_next):
        # Never silently disregard a filter accidentally put in the URL.
        if request.url.path in {"/research", "/count", "/api/research", "/api/count"} and request.scope["query_string"]:
            response = refuse("invalid_request")
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid_body(request, error):
        # The default validation response can include the rejected input.
        return refuse("invalid_request")

    def respond(filters):
        result = counts.count(filters)
        if result["status"] == "ok":
            return Count.model_validate(result)
        return refuse(result["status"])

    @api.get("/health", include_in_schema=False)
    @api.get("/api/health", summary="Check that the HTTP service is running")
    def health():
        return {"status": "ok"}

    @api.get("/api/research", response_model=Count, responses=ERRORS,
             summary="Run the hackathon research question")
    def research():
        """Diabetes at any time, age 18+ at first metformin use and later HbA1c above 5.7%."""
        return respond(CHALLENGE)

    @api.post("/count", response_model=Count, include_in_schema=False)
    @api.post("/api/count", response_model=Count, responses=ERRORS,
              summary="Count distinct patients matching all supplied filters")
    def count(filters: Filters):
        """Omit unused filters. Repeated prescriptions and tests count once per patient."""
        return respond(filters.model_dump(exclude_unset=True))

    mount_dashboard(api, database, research)
    return api


app = create_app()
