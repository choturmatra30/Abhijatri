"""Live hotels, restaurants and sights from Google (Places API (New), Text Search), best rated first.

Kept apart from the estimator on purpose (Docs/Decisions.md, 7 Dec 2026):

- Google's terms forbid storing, caching or building our own content from its data, so nothing here is written
  to the database, a cache or a seed file, every answer is ``no-store``, and no price or rating reaches an estimate.
- The request holds only the destination, the kind and the language: no user, network or trip data.
- The key is a server secret sent in a header, never in a URL, an answer or a log line.
- Every call is counted in the database before it is made. Past ``GOOGLE_PLACES_DAILY_LIMIT`` no call is made,
  so one visitor or a loop cannot run up a bill.

Without a key, past the limit or when Google fails, the caller gets ``503 LIVE_PLACES_UNAVAILABLE``.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal

import httpx
from fastapi import Depends
from sqlalchemy.orm import Session

from app import abuse, crypto
from app.config import get_settings
from app.errors import ApiError
from app.models import Destination, DestinationStatus
from app.ops import events
from app.planner import schemas as S
from app.planner import texts as T

logger = logging.getLogger(__name__)

SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
ATTRIBUTION = "Google Maps"
# rating, userRatingCount and the price fields make this a Text Search Enterprise call; the others add no cost.
FIELDS = (
    "id", "displayName", "shortFormattedAddress", "primaryTypeDisplayName", "businessStatus", "googleMapsUri",
    "rating", "userRatingCount", "priceLevel", "priceRange", "attributions",
)
FIELD_MASK = ",".join(f"places.{name}" for name in FIELDS)
KINDS: dict[S.LivePlaceKind, tuple[str, str]] = {  # kind -> (search words, Google place type)
    "hotel": ("hotels and resorts", "lodging"),
    "restaurant": ("restaurants", "restaurant"),
    "attraction": ("tourist attractions", "tourist_attraction"),
}
PRICE_LEVELS: dict[str, S.LivePriceLevel] = {
    "PRICE_LEVEL_FREE": "free",
    "PRICE_LEVEL_INEXPENSIVE": "inexpensive",
    "PRICE_LEVEL_MODERATE": "moderate",
    "PRICE_LEVEL_EXPENSIVE": "expensive",
    "PRICE_LEVEL_VERY_EXPENSIVE": "very_expensive",
}
BIAS_RADIUS_METRES = 30000.0
PAGE_SIZE = 20
MAX_RESULTS = 10
# A 5.0 from two people must not beat a 4.6 from two thousand: ratings are pulled towards 4.0 as if every
# place also had 50 average reviews. Only the order uses this; the rating shown is Google's own.
PRIOR_MEAN = 4.0
PRIOR_WEIGHT = 50


class PlacesError(Exception):
    """Google did not give a usable answer. The message never holds the key or Google's text."""


@dataclass(frozen=True)
class Query:
    destination_en: str
    kind: S.LivePlaceKind
    language: Literal["bn", "en"]
    latitude: float | None
    longitude: float | None


def search(query: Query, *, transport: httpx.BaseTransport | None = None) -> list[dict[str, Any]]:
    """One Text Search call. Raises ``PlacesError``; never retries, because every call is billed."""
    settings = get_settings()
    words, place_type = KINDS[query.kind]
    body: dict[str, Any] = {
        "textQuery": f"{words} in {query.destination_en}, Bangladesh",
        "includedType": place_type,
        "languageCode": query.language,
        "regionCode": "BD",
        "pageSize": PAGE_SIZE,
    }
    if query.latitude is not None and query.longitude is not None:
        center = {"latitude": query.latitude, "longitude": query.longitude}
        body["locationBias"] = {"circle": {"center": center, "radius": BIAS_RADIUS_METRES}}
    headers = {"X-Goog-Api-Key": settings.google_places_api_key or "", "X-Goog-FieldMask": FIELD_MASK}
    try:
        with httpx.Client(timeout=settings.google_places_timeout_seconds, transport=transport) as client:
            response = client.post(SEARCH_URL, json=body, headers=headers)
            response.raise_for_status()
            answer = response.json()
    except httpx.HTTPStatusError as error:
        raise PlacesError(f"HTTP {error.response.status_code}") from None
    except (httpx.HTTPError, ValueError) as error:
        raise PlacesError(type(error).__name__) from None
    places = answer.get("places", []) if isinstance(answer, dict) else None  # no match is an empty object
    if not isinstance(places, list):
        raise PlacesError("unexpected answer")
    return [p for p in places if isinstance(p, dict)]


PlacesSearch = Callable[[Query], list[dict[str, Any]]]


def get_places_search() -> PlacesSearch:
    """Dependency so tests can substitute the call."""
    return search


PlacesSearchDep = Annotated[PlacesSearch, Depends(get_places_search)]


def weighted(rating: float, count: int) -> float:
    return (rating * count + PRIOR_MEAN * PRIOR_WEIGHT) / (count + PRIOR_WEIGHT)


def _text(value: Any) -> str | None:
    text = value.get("text") if isinstance(value, dict) else value
    return text if isinstance(text, str) and text else None


def _https(value: Any) -> str | None:
    """Only https links are passed on, so a bad answer cannot put another scheme in an href."""
    return value if isinstance(value, str) and value.startswith("https://") else None


def _units(value: Any) -> int | None:
    try:
        return int(value["units"])  # Google sends int64 as text
    except (KeyError, TypeError, ValueError):
        return None


def _price_range(value: Any) -> S.LivePriceRange | None:
    if not isinstance(value, dict):
        return None
    ends = [value.get("startPrice"), value.get("endPrice")]
    codes = [e["currencyCode"] for e in ends if isinstance(e, dict) and isinstance(e.get("currencyCode"), str)]
    low, high = _units(ends[0]), _units(ends[1])
    if not codes or (low is None and high is None):
        return None
    return S.LivePriceRange(currency=codes[0], low=low, high=high)


def _place(raw: dict[str, Any]) -> S.LivePlace | None:
    """A rated place that is open for business, or ``None``."""
    name, link, place_id = _text(raw.get("displayName")), _https(raw.get("googleMapsUri")), raw.get("id")
    rating, count = raw.get("rating"), raw.get("userRatingCount")
    if raw.get("businessStatus") != "OPERATIONAL" or not name or not link or not isinstance(place_id, str):
        return None
    if not isinstance(rating, (int, float)) or not isinstance(count, int) or count < 1:
        return None
    credits = raw.get("attributions")
    return S.LivePlace(
        rank=0,
        place_id=place_id,
        name=name,
        address=_text(raw.get("shortFormattedAddress")),
        type_label=_text(raw.get("primaryTypeDisplayName")),
        rating=float(rating),
        rating_count=count,
        price_level=PRICE_LEVELS.get(str(raw.get("priceLevel"))),
        price_range=_price_range(raw.get("priceRange")),
        google_maps_uri=link,
        attributions=[
            S.LiveAttribution(provider=c["provider"], uri=_https(c.get("providerUri")))
            for c in (credits if isinstance(credits, list) else [])
            if isinstance(c, dict) and isinstance(c.get("provider"), str)
        ],
    )


def ranked(raw: list[dict[str, Any]]) -> list[S.LivePlace]:
    places = [p for p in map(_place, raw) if p is not None]
    places.sort(key=lambda p: (-weighted(p.rating, p.rating_count), -p.rating_count, p.name))
    return [p.model_copy(update={"rank": n}) for n, p in enumerate(places[:MAX_RESULTS], start=1)]


def _count_call(sessions: abuse.SessionFactory) -> None:
    rule = abuse.Rule("live_places:all:24h", abuse.DAY, get_settings().google_places_daily_limit)
    key = crypto.digest("abhijatri:live-places:v1", crypto.current_key_id(), "all")
    wait = abuse.hit(sessions, rule, key)[1]
    if wait is not None:
        events.count("live_places.capped")
        raise ApiError("LIVE_PLACES_UNAVAILABLE", headers={"Retry-After": str(wait)})


def live_places(
    session: Session,
    sessions: abuse.SessionFactory,
    destination_id: uuid.UUID,
    kind: S.LivePlaceKind,
    language: Literal["bn", "en"],
    call: PlacesSearch,
) -> S.LivePlaces:
    destination = session.get(Destination, destination_id)
    if destination is None or destination.status != DestinationStatus.PUBLISHED:
        raise ApiError("NOT_FOUND")
    if not get_settings().google_places_api_key:
        raise ApiError("LIVE_PLACES_UNAVAILABLE")
    ref = S.DestinationRef(id=destination.id, name=S.Bilingual(bn=destination.name_bn, en=destination.name_en))
    query = Query(
        destination_en=destination.name_en,
        kind=kind,
        language=language,
        latitude=float(destination.latitude) if destination.latitude is not None else None,
        longitude=float(destination.longitude) if destination.longitude is not None else None,
    )
    session.rollback()  # nothing was written; give the connection back before waiting for Google
    _count_call(sessions)
    events.count("live_places.requested")
    try:
        raw = call(query)
    except PlacesError as error:
        logger.warning("live places failed: %s", error)
        events.count("live_places.failed")
        raise ApiError("LIVE_PLACES_UNAVAILABLE") from error
    return S.LivePlaces(
        destination=ref,
        kind=kind,
        language=language,
        attribution=ATTRIBUTION,
        note=S.Bilingual(**T.LIVE_PLACES_NOTE),
        items=ranked(raw),
    )
