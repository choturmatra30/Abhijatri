"""Public cost planner routes (Gantt E07; Docs/api/API.md 5.24). No sign-in, no personal data.

The three GET routes join the public-cache allowlist (Security 7.1) with a short TTL and a weak ETag;
``POST /planner/estimates`` is a calculation, answered ``no-store`` and rate-limited like other public
routes (Cost-Planner.md 15).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_session
from app.destination_api import _public
from app.limits import limiter
from app.planner import schemas as S
from app.planner import service

router = APIRouter(prefix="/api/v1/planner", tags=["planner"])
DbSession = Annotated[Session, Depends(get_session)]


@router.get("/rules", response_model=S.RulesResponse)
@limiter.limit("60/minute")
def planner_rules(request: Request, response: Response) -> BaseModel | Response:
    """The frozen rule set (version, limits, units, season factors, confidence constants)."""
    return _public(request, response, service.rules_summary())


@router.get("/destinations", response_model=S.PlannerDestinationList)
@limiter.limit("60/minute")
def planner_destinations(request: Request, response: Response, session: DbSession) -> BaseModel | Response:
    """Published destinations that have published prices, with the tiers covered."""
    return _public(request, response, service.destinations(session))


@router.get("/destinations/{destination_id}/options", response_model=S.OptionsResponse)
@limiter.limit("60/minute")
def planner_options(request: Request, response: Response, destination_id: uuid.UUID, session: DbSession) -> BaseModel | Response:
    """What can be chosen for a trip, per tier, with indicative unit prices and the season calendar."""
    return _public(request, response, service.options(session, destination_id))


@router.post("/estimates", response_model=S.EstimateResult)
@limiter.limit("30/minute")
def create_estimate(request: Request, response: Response, body: S.EstimateRequest, session: DbSession) -> S.EstimateResult:
    """Calculate an itemised, source-dated estimate. Nothing is stored."""
    response.headers["Cache-Control"] = "no-store"
    return service.calculate(session, body)
