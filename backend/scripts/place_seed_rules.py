"""What a seeded place or listing must have before it is written (#266 scope 1 and 7, R4, R9)."""

import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

FACILITIES = frozenset({"ac", "breakfast", "hot_water", "parking", "pool", "restaurant", "room_service", "spa", "tv", "water_park", "wifi"})
# Google and booking sites are never a source (R9): their terms do not allow copying, and their ratings are not ours.
FORBIDDEN_SOURCES = ("google.", "goo.gl", "booking.com", "agoda.", "tripadvisor.", "expedia.", "hotels.com", "airbnb.", "trip.com", "trivago.")
OPEN_PHOTO_LICENCE = re.compile(r"^(CC BY(-SA)? [0-9.]+|CC0|Public domain|Abhijatri team photo)$")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PHONE = re.compile(r"^\+?[0-9][0-9 -]{2,30}$")
PROVENANCE = ("source_type", "source_ref", "publisher", "effective_on", "licence")
FORBIDDEN_FIELDS = ("rating", "stars", "review_count", "score")
BANDS = {"budget": (0, 3000), "mid": (3000, 8000), "premium": (8000, 10**9)}


def _source_problems(source: object) -> list[str]:
    if not isinstance(source, str) or not source.startswith("https://"):
        return ["the source must be an https address a reviewer can open"]
    host = (urlsplit(source).hostname or "").lower()
    if any(name in host for name in FORBIDDEN_SOURCES):
        return [f"{host} is not an allowed source"]
    return []


def _checked_problems(what: str, value: object, today: date) -> list[str]:
    if not isinstance(value, date):
        return [f"{what} has no checked date"]
    return [f"{what} was checked in the future"] if value > today else []


def _common(item: dict, checked: date, today: date) -> list[str]:
    problems = [f"{name} is missing" for name in PROVENANCE if not item.get(name)]
    problems += [f"{name} is empty" for name in ("name_bn", "name_en", "summary_bn", "summary_en") if not str(item.get(name) or "").strip()]
    problems += [f"{name} is never stored" for name in FORBIDDEN_FIELDS if name in item]
    if not SLUG.fullmatch(str(item.get("key", ""))):
        problems.append("the key is not a slug")
    if "source_ref" in item:
        problems += _source_problems(item["source_ref"])
    return problems + _checked_problems("the record", item.get("verified_on", checked), today)


def _point(item: dict) -> bool:
    # Bangladesh, generously: catches swapped or mistyped coordinates.
    return 20 <= Decimal(item["latitude"]) <= 27 and 88 <= Decimal(item["longitude"]) <= 93


def place_problems(place: dict, checked: date, today: date) -> list[str]:
    problems = _common(place, checked, today)
    if not place.get("latitude") or not place.get("longitude") or not _point(place):
        problems.append("a place needs a map point in Bangladesh")
    photo = place.get("photo")
    if photo is not None:
        for name in ("src", "credit", "licence", "source_url", "alt_bn", "alt_en"):
            if not str(photo.get(name) or "").strip():
                problems.append(f"the photo has no {name}")
        if not OPEN_PHOTO_LICENCE.fullmatch(str(photo.get("licence", ""))):
            problems.append("the photo licence does not allow reuse")
        if not str(photo.get("src", "")).startswith("/images/"):
            problems.append("the photo must be served by this site")
    visit = place.get("visit")
    if visit is not None:
        problems += _source_problems(visit.get("source_ref")) + _checked_problems("the visit information", visit.get("verified_on"), today)
    return problems


def listing_problems(listing: dict, checked: date, today: date) -> list[str]:
    problems = _common(listing, checked, today)
    kind, band, price = listing.get("kind"), listing.get("price_band"), listing.get("price")
    if kind not in ("stay", "eat", "do"):
        problems.append("the kind must be stay, eat or do")
    if kind == "stay" and band is None:
        problems.append("a stay needs a price band")
    if kind == "stay" and price is None:
        problems.append("a stay needs a sourced price for its band")
    if price is not None:
        problems += _source_problems(price.get("source_ref")) + _checked_problems("the price", price.get("verified_on"), today)
        if not 0 <= price["min"] <= price["max"]:
            problems.append("the price range is the wrong way round")
        if kind == "stay" and band in BANDS and not BANDS[band][0] <= price["min"] < BANDS[band][1]:
            # A dormitory bed can start lower, so a budget place may reach into higher room prices, never the reverse.
            problems.append(f"the lowest price does not fit the {band} band")
    unknown = set(listing.get("facilities", ())) - FACILITIES
    if unknown:
        problems.append(f"unknown facilities: {', '.join(sorted(unknown))}")
    if listing.get("phone") and not PHONE.fullmatch(listing["phone"]):
        problems.append("the phone number is not valid")
    if bool(listing.get("latitude")) != bool(listing.get("longitude")) or (listing.get("latitude") and not _point(listing)):
        problems.append("the map point is incomplete or outside Bangladesh")
    return problems


def check(places_by_destination: dict[str, list[dict]], checked: date, today: date) -> list[str]:
    """Every problem in the content file, each with the record it belongs to; empty when all of it may be written."""
    found: list[str] = []
    for destination, places in places_by_destination.items():
        keys: set[str] = set()
        for place in places:
            name = f"{destination}/{place.get('key')}"
            found += [f"{name}: {problem}" for problem in place_problems(place, checked, today)]
            if place.get("key") in keys:
                found.append(f"{name}: the key is used twice")
            keys.add(str(place.get("key")))
            listing_keys: set[str] = set()
            for listing in place.get("listings", ()):
                label = f"{name}/{listing.get('key')}"
                found += [f"{label}: {problem}" for problem in listing_problems(listing, checked, today)]
                if listing.get("key") in listing_keys:
                    found.append(f"{label}: the key is used twice")
                listing_keys.add(str(listing.get("key")))
    return found
