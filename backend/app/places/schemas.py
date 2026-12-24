"""Public shapes of places and listings (#266; API.md 5.28).

``refresh_due_on`` and ``price_refresh_due_on`` let every client, also one that is offline, apply the same rule:
after that day the fact is shown as "not recently verified". Being checked by staff is live state, so it is on the
public responses and never inside an offline pack.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.provenance import Provenance

PlaceType = Literal["beach", "nature", "waterfall", "river", "park", "heritage", "religious", "viewpoint", "museum", "town"]
ListingKind = Literal["stay", "eat", "do"]
PriceBand = Literal["budget", "mid", "premium"]
PriceUnit = Literal["room_night", "person_meal", "person", "boat_trip", "vehicle_trip", "group"]


class PlacePhoto(BaseModel):
    """A team or openly licensed photo that this site serves itself, always with its credit."""

    src: str
    alt_bn: str
    alt_en: str
    credit: str
    licence: str
    source_url: str


class VisitInfo(BaseModel):
    """Entry fee and opening hours, with their own source and checked date."""

    fee_min_bdt: int | None
    fee_max_bdt: int | None
    fee_note_bn: str | None
    fee_note_en: str | None
    hours_bn: str | None
    hours_en: str | None
    verified_on: date
    refresh_due_on: date
    source_ref: str
    is_estimate: bool


class PlaceBase(BaseModel):
    id: uuid.UUID
    destination_id: uuid.UUID
    slug: str
    place_type: PlaceType
    name_bn: str
    name_en: str
    summary_bn: str
    summary_en: str
    latitude: float
    longitude: float
    visit_info: VisitInfo | None
    photo: PlacePhoto | None
    is_estimate: bool
    refresh_due_on: date
    provenance: Provenance


class ListingPrice(BaseModel):
    min_bdt: int
    max_bdt: int
    unit: PriceUnit
    verified_on: date
    refresh_due_on: date
    source_ref: str
    is_estimate: bool


class ListingBase(BaseModel):
    id: uuid.UUID
    place_id: uuid.UUID
    kind: ListingKind
    name_bn: str
    name_en: str
    summary_bn: str
    summary_en: str
    price_band: PriceBand | None
    price: ListingPrice | None
    facilities: list[str]
    phone: str | None
    website: str | None
    address_bn: str | None
    address_en: str | None
    latitude: float | None
    longitude: float | None
    distance_km: float | None
    is_estimate: bool
    refresh_due_on: date
    provenance: Provenance


class ReviewPlace(BaseModel):
    """The place named on a review."""

    id: uuid.UUID
    slug: str
    name_bn: str
    name_en: str


class PlaceRating(BaseModel):
    average: float | None
    score: float | None
    count: int


class PlaceReviewSummary(BaseModel):
    """Counts and ratings of one place. The two audiences are never added together (Review.md 6)."""

    place_id: uuid.UUID
    review_count: int
    media_count: int
    # Verified Members; average and score stay null below ``min_reviews_for_score``.
    community_rating: PlaceRating
    guest_feedback: PlaceRating
    min_reviews_for_score: int


class PlaceCard(PlaceBase):
    stay_count: int
    eat_count: int
    do_count: int
    review_count: int
    being_checked: bool


class PlaceList(BaseModel):
    destination_id: uuid.UUID
    as_of: date
    items: list[PlaceCard]


class Listing(ListingBase):
    being_checked: bool


class PlaceDetail(PlaceCard):
    destination_name_bn: str
    destination_name_en: str
    as_of: date
    stays: list[Listing]
    eats: list[Listing]
    activities: list[Listing]


class PackListing(ListingBase):
    pass


class PackPlace(PlaceBase):
    listings: list[PackListing]


# ---- "Report wrong info" ----

InfoReportReason = Literal["closed", "wrong_price", "wrong_contact", "wrong_location", "other"]


class InfoReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason_code: InfoReportReason
    note: str | None = Field(default=None, max_length=500)


class AnonymousInfoReportIn(InfoReportIn):
    target_type: Literal["place", "listing"]
    target_id: uuid.UUID
    turnstile_token: str | None = Field(default=None, max_length=2048, repr=False)


class InfoReportCreated(BaseModel):
    report_id: uuid.UUID
    state: str
    created_at: datetime


class Received(BaseModel):
    received: bool
