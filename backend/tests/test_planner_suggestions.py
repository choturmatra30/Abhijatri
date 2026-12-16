"""Destination suggestions (API.md 5.24.6): choice of options, order, budget, advisories. Test IDs PLN-SUG-01 to PLN-SUG-09.

The catalogue is tests/planner_support.py. Its default trip (3 weekdays, 4 people, standard) with the cheaper
"launch" costs, expected: 4*900 + 2 rooms*2 nights*3000 + 4*3 days*3 meals*250 + 4*50 = 3600 + 12000 + 9000 + 200 = 24800;
high: 4000 + 16000 + 10800 + 200 = 31000.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import planner_support as P
import pytest
import test_auth as support
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdvisorySeverity,
    DestinationAdvisory,
    DestinationRatingStats,
    DestinationStatus,
    SourceType,
)
from app.planner.models import PlannerPriceRecord
from app.planner.service import today

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration

URL = "/api/v1/planner/suggestions"
START = P.next_weekday(0)


def ask(client: TestClient, **overrides: Any) -> list[dict[str, Any]]:
    body: dict[str, Any] = {"start_date": START.isoformat(), "days": 3, "party": 4, "tier": "standard", **overrides}
    response = client.post(URL, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()["items"]


def names(items: list[dict[str, Any]]) -> list[str]:
    return [i["destination"]["name"]["en"] for i in items]


def rate(session: Session, cat: P.Catalogue, total: int, count: int) -> None:
    session.add(DestinationRatingStats(destination_id=cat.destination.id, community_rating_sum=total, community_rating_count=count))
    session.commit()


def advise(session: Session, cat: P.Catalogue, severity: AdvisorySeverity, start: date, end: date, **extra: Any) -> None:
    session.add(DestinationAdvisory(
        id=uuid.uuid4(), destination_id=cat.destination.id, severity=severity, title_bn="সতর্কতা", title_en="Notice",
        text_bn="লেখা", text_en="Text", effective_on=start, valid_until=end, verified_on=today(), source_type=SourceType.TEAM_RESEARCH,
        source_ref="https://example.org", publisher="Test", licence="Test", researcher="Test", **{"is_published": True, **extra},
    ))
    session.commit()


# PLN-SUG-01
def test_the_cheapest_option_is_used_and_matches_the_estimate(client: TestClient, postgres_session: Session) -> None:
    cat = P.build(postgres_session)
    [item] = ask(client)
    assert item["estimate_choices"]["intercity_transport"] == "launch" and item["estimate_choices"]["accommodation"] == "room"
    assert item["total"]["expected"] == "24800" and item["total"]["high"] == "31000"
    assert item["complete"] is True and item["budget_fit"] is None and item["availability"] == "open" and item["rank"] == 1
    estimate = client.post("/api/v1/planner/estimates", json=P.trip(cat, choices=item["estimate_choices"])).json()
    assert estimate["total"] == item["total"] and estimate["catalogue_version"] == item["catalogue_version"]


# PLN-SUG-02
@pytest.mark.parametrize(("budget", "fit"), [(31000, "within"), (30999, "tight"), (24800, "tight"), (24799, "over")])
def test_budget_fit(client: TestClient, postgres_session: Session, budget: int, fit: str) -> None:
    P.build(postgres_session)
    [item] = ask(client, budget_total=budget)
    assert item["budget_fit"] == fit and fit in [r["code"] for r in item["reasons"]]


# PLN-SUG-03
def test_community_rating_decides_then_cost_then_name(client: TestClient, postgres_session: Session) -> None:
    cats = {n: P.build(postgres_session, name_en=n) for n in ("Bpur", "Apur", "Good", "Best", "Few")}
    rate(postgres_session, cats["Good"], 40, 10)
    rate(postgres_session, cats["Best"], 48, 10)
    rate(postgres_session, cats["Few"], 20, 4)  # below the public threshold: no rating, and no advantage
    items = ask(client)
    assert names(items) == ["Best", "Good", "Apur", "Bpur", "Few"]
    assert items[0]["rating"] == {"score": 4.4, "count": 10} and items[4]["rating"] is None  # (48 + 17.5) / 15 = 4.37
    assert names(ask(client, limit=2)) == ["Best", "Good"]


# PLN-SUG-04
def test_a_critical_advisory_on_the_trip_dates_goes_last(client: TestClient, postgres_session: Session) -> None:
    closed, later, safe = (P.build(postgres_session, name_en=n) for n in ("Aclosed", "Bsoon", "Zsafe"))
    rate(postgres_session, closed, 50, 10)
    advise(postgres_session, closed, AdvisorySeverity.CRITICAL, START + timedelta(days=2), START + timedelta(days=60))
    advise(postgres_session, later, AdvisorySeverity.CRITICAL, today() - timedelta(days=3), START - timedelta(days=1))
    advise(postgres_session, safe, AdvisorySeverity.WARNING, today(), START + timedelta(days=60))
    items = ask(client)
    assert [(i["destination"]["name"]["en"], i["availability"]) for i in items] == [
        ("Zsafe", "open"), ("Bsoon", "check_first"), ("Aclosed", "avoid"),
    ]
    assert items[2]["advisories"][0]["severity"] == "CRITICAL" and items[2]["reasons"][0]["code"] == "avoid"


# PLN-SUG-05
def test_past_future_and_unpublished_advisories_do_not_count(client: TestClient, postgres_session: Session) -> None:
    cat = P.build(postgres_session)
    critical = AdvisorySeverity.CRITICAL
    advise(postgres_session, cat, critical, today() - timedelta(days=30), today() - timedelta(days=1))
    advise(postgres_session, cat, critical, START + timedelta(days=3), START + timedelta(days=90))  # the day after the trip
    advise(postgres_session, cat, critical, today(), START + timedelta(days=9), is_published=False)
    [item] = ask(client)
    assert item["availability"] == "open" and item["advisories"] == []


# PLN-SUG-06
def test_missing_prices_are_said_and_rank_below_complete(client: TestClient, postgres_session: Session) -> None:
    partial_cat = P.build(postgres_session, name_en="Apartial")
    P.build(postgres_session, name_en="Zfull")
    partial_cat.records["room"].status = "draft"
    partial_cat.records["meals"].status = "draft"
    postgres_session.commit()
    first, second = ask(client, budget_total=1_000_000)
    assert first["budget_fit"] == "within" and second["budget_fit"] == "unknown"
    assert second["complete"] is False and "Meals" in [m["en"] for m in second["missing"]]
    assert "incomplete" in [r["code"] for r in second["reasons"]]


# PLN-SUG-07
def test_a_day_trip_needs_no_room_but_a_package_is_not_dropped(client: TestClient, postgres_session: Session) -> None:
    P.build(postgres_session, name_en="Roompur")
    boat = P.build(postgres_session, name_en="Boatpur")
    old = postgres_session.scalars(select(PlannerPriceRecord).where(PlannerPriceRecord.item_id == boat.items["room"].id)).one()
    old.status = "retired"
    postgres_session.add(P.record(boat.items["room"], "standard", "per_person", 7500, 9000, 10500))
    postgres_session.commit()
    by_name = {i["destination"]["name"]["en"]: i for i in ask(client, days=1)}
    assert by_name["Roompur"]["complete"] is True and by_name["Roompur"]["estimate_choices"]["accommodation"] is None
    assert by_name["Boatpur"]["complete"] is False and [m["en"] for m in by_name["Boatpur"]["missing"]] == ["Where to stay"]
    stay = {i["destination"]["name"]["en"]: i for i in ask(client)}["Boatpur"]
    assert stay["complete"] is True and stay["estimate_choices"]["accommodation"] == "room"


# PLN-SUG-08
def test_only_published_destinations_priced_in_the_tier(client: TestClient, postgres_session: Session) -> None:
    P.build(postgres_session)
    P.build(postgres_session, name_en="Draftpur", status=DestinationStatus.DRAFT)
    assert names(ask(client)) == ["Testpur"]
    assert ask(client, tier="premium") == []


# PLN-SUG-09
@pytest.mark.parametrize(
    "bad",
    [{"start_date": (today() - timedelta(days=1)).isoformat()}, {"days": 15}, {"days": 3, "nights": 9}, {"budget_total": 0},
     {"limit": 21}, {"name": "someone"}],
)
def test_bad_requests_are_422_even_with_no_destination(client: TestClient, bad: dict[str, Any]) -> None:
    body = {"start_date": START.isoformat(), "days": 3, "party": 4, "tier": "standard", **bad}
    response = client.post(URL, json=body)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_FAILED"
