"""How old a field report is (Community-Backend 7.4). Pure: nothing here is stored or reads the clock.

``observed_on`` is a calendar date, compared with today's date in Asia/Dhaka. A 3-day window means stale when the
report is more than 3 days old, so day 3 is still fresh.
"""

from collections.abc import Mapping
from datetime import date
from typing import Any

from app.config import Settings


def windows(settings: Settings) -> dict[str, int]:
    return {
        "WEATHER": settings.community_stale_days_weather,
        "CROWD": settings.community_stale_days_crowd,
        "ROAD": settings.community_stale_days_road,
        "PRICE": settings.community_stale_days_price,
        "CLOSURE": settings.community_stale_days_closure,
        "SAFETY": settings.community_stale_days_safety,
    }


def freshness(subject: str, observed_on: date, today_dhaka: date, stale_after: Mapping[str, int]) -> dict[str, Any]:
    age = (today_dhaka - observed_on).days
    window = stale_after[subject]
    return {"age_days": age, "stale": age > window, "stale_after_days": window}


def date_allowed(observed_on: date, today_dhaka: date, max_age_days: int) -> bool:
    return 0 <= (today_dhaka - observed_on).days <= max_age_days
