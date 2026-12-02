"""A small, hand-checkable planner catalogue for the HTTP, trip-brief and admin tests.

Dates are relative to the server's Asia/Dhaka date, so the records stay fresh whenever the suite runs.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models import Destination, DestinationStatus
from app.planner.models import PlannerItem, PlannerPriceRecord
from app.planner.service import today

PROVENANCE = {
    "source_ref": "Test fixture",
    "publisher": "Test publisher",
    "licence": "Test data",
    "researcher": "Test researcher",
}


@dataclass
class Catalogue:
    destination: Destination
    items: dict[str, PlannerItem]
    records: dict[str, PlannerPriceRecord]


def next_weekday(weekday: int, after: date | None = None, *, weeks_ahead: int = 2) -> date:
    """The given weekday (Monday = 0) at least ``weeks_ahead`` weeks from today."""
    start = (after or today()) + timedelta(weeks=weeks_ahead)
    return start + timedelta(days=(weekday - start.weekday()) % 7)


def record(item: PlannerItem, tier: str, unit: str, low: int, expected: int, high: int, *, source: str = "community_report",
           reports: int = 3, verified_days_ago: int = 10, status: str = "published", **extra: Any) -> PlannerPriceRecord:
    return PlannerPriceRecord(
        id=uuid.uuid4(), item_id=item.id, tier=tier, unit=unit, low=low, expected=expected, high=high, source_type=source,
        reports=reports, verified_on=today() - timedelta(days=verified_days_ago), status=status, **PROVENANCE, **extra,
    )


def build(session: Session, *, name_en: str = "Testpur", status: DestinationStatus = DestinationStatus.PUBLISHED) -> Catalogue:
    """Bus and boat to choose from, a room, meals, an official entry fee and an optional boat trip."""
    destination = Destination(id=uuid.uuid4(), status=status, name_bn="টেস্টপুর", name_en=name_en, region_en="Test Division")
    session.add(destination)
    session.flush()

    def item(key: str, category: str, selection: str, group: str | None, order: int) -> PlannerItem:
        row = PlannerItem(id=uuid.uuid4(), destination_id=destination.id, item_key=key, category=category, selection=selection,
                          choice_group=group, name_bn=f"{key} (বাংলা)", name_en=key.replace("-", " ").title(), sort_order=order)
        session.add(row)
        return row

    items = {
        "bus": item("bus", "intercity_transport", "choice", "intercity_transport", 10),
        "launch": item("launch", "intercity_transport", "choice", "intercity_transport", 11),
        "room": item("room", "accommodation", "choice", "accommodation", 20),
        "meals": item("meals", "food", "required", None, 30),
        "entry": item("entry", "entry_fee", "required", None, 40),
        "boat-trip": item("boat-trip", "activity", "optional", None, 50),
    }
    session.flush()
    records = {
        "bus": record(items["bus"], "standard", "per_person", 1000, 1200, 1400, source="verified_operator"),
        "launch": record(items["launch"], "standard", "per_person", 800, 900, 1000),
        "room": record(items["room"], "standard", "per_room", 2000, 3000, 4000, capacity=2),
        "meals": record(items["meals"], "standard", "per_meal", 200, 250, 300, reports=2),
        "entry": record(items["entry"], "standard", "per_entry", 50, 50, 50, source="official", reports=0),
        "boat-trip": record(items["boat-trip"], "standard", "per_group", 600, 600, 600, capacity=5, basis="trip"),
        "bus-economy": record(items["bus"], "economy", "per_person", 600, 700, 800, source="verified_operator"),
    }
    session.add_all(records.values())
    session.commit()
    return Catalogue(destination, items, records)


def trip(catalogue: Catalogue, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "destination_id": str(catalogue.destination.id),
        "start_date": next_weekday(0).isoformat(),  # a Monday: no weekend inside a 3-day trip
        "days": 3,
        "party": 4,
        "tier": "standard",
        "choices": {"intercity_transport": "bus", "accommodation": "room"},
    }
    body.update(overrides)
    return body
