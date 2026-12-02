"""Request and response models for the planner API (Cost-Planner.md 12; Docs/api/API.md 5.24).

Money: exact values are decimal **strings** (e.g. ``"6939.5"``), never floats, so a client can reproduce the
calculation; display values are whole BDT integers rounded to the nearest 10. Every user-facing text has
``bn`` and ``en``.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.planner import rules as R

KEY_PATTERN = r"^[a-z0-9][a-z0-9_-]{1,63}$"
KEY = Field(default=None, min_length=2, max_length=64, pattern=KEY_PATTERN)
ItemKey = Annotated[str, StringConstraints(min_length=2, max_length=64, pattern=KEY_PATTERN)]
# A literal, not the enum: the contract already has a different `SourceType` (destination content), and two
# enums with one name would rename both schemas in the OpenAPI document.
PlannerSourceType = Literal["official", "verified_operator", "community_report"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bilingual(BaseModel):
    bn: str
    en: str


# ---- requests ------------------------------------------------------------------------------------------------


class ChoicesIn(Strict):
    """One item key per choice group (``null`` = not needed) and any optional activities."""

    intercity_transport: str | None = KEY
    accommodation: str | None = KEY
    local_transport: str | None = KEY
    activities: list[ItemKey] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _activities_unique(self) -> ChoicesIn:
        if len(set(self.activities)) != len(self.activities):
            raise ValueError("activities must not repeat")
        return self


class TravellerTypes(Strict):
    """Shown with the estimate; does not change a price in v1 (Cost-Planner.md D2)."""

    adults: int = Field(default=0, ge=0, le=R.MAX_PARTY)
    students: int = Field(default=0, ge=0, le=R.MAX_PARTY)
    children: int = Field(default=0, ge=0, le=R.MAX_PARTY)

    @property
    def total(self) -> int:
        return self.adults + self.students + self.children


class TripIn(Strict):
    """The trip to estimate. Limits from Cost-Planner.md 3; cross-field limits are checked by the engine."""

    start_date: date
    days: int = Field(ge=R.MIN_DAYS, le=R.MAX_DAYS)
    nights: int | None = Field(default=None, ge=0, le=R.MAX_DAYS)
    party: int = Field(ge=R.MIN_PARTY, le=R.MAX_PARTY)
    tier: R.Tier
    meals_per_day: int = Field(default=R.DEFAULT_MEALS_PER_DAY, ge=R.MIN_MEALS_PER_DAY, le=R.MAX_MEALS_PER_DAY)
    vehicle_days: int | None = Field(default=None, ge=1, le=R.MAX_DAYS)
    choices: ChoicesIn = Field(default_factory=ChoicesIn)
    traveller_types: TravellerTypes | None = None

    @model_validator(mode="after")
    def _types_match_party(self) -> TripIn:
        if self.traveller_types is not None and self.traveller_types.total not in (0, self.party):
            raise ValueError("traveller_types must add up to party")
        return self


class EstimateRequest(TripIn):
    destination_id: uuid.UUID


# ---- responses -----------------------------------------------------------------------------------------------


class MoneyRange(BaseModel):
    low: str
    expected: str
    high: str


class DisplayRange(BaseModel):
    low: int
    expected: int
    high: int


class Source(BaseModel):
    type: PlannerSourceType
    label: Bilingual
    reference: str
    url: str | None
    publisher: str
    verified_on: date
    valid_until: date | None


class EstimateLine(BaseModel):
    item_key: str
    name: Bilingual
    category: R.Category
    category_label: Bilingual
    unit: R.PricingUnit
    unit_label: Bilingual
    quantity: int
    periods: str = Field(description="Sum of season factors over the chargeable periods (Σs), exact")
    shared: bool
    cost: MoneyRange
    display: DisplayRange
    record_id: str
    source: Source
    stale: bool
    confidence: str = Field(description="Line confidence C, 4 decimals")
    confidence_components: dict[str, str]
    is_demo: bool


class ItemRef(BaseModel):
    item_key: str
    name: Bilingual


class Notice(BaseModel):
    code: str
    record_id: str | None = None
    text: Bilingual


class Confidence(BaseModel):
    score: str
    label: R.ConfidenceLabel
    text: Bilingual


class DestinationRef(BaseModel):
    id: uuid.UUID
    name: Bilingual


class TripEcho(BaseModel):
    start_date: date
    end_date: date
    days: int
    nights: int
    party: int
    tier: R.Tier
    tier_label: Bilingual
    meals_per_day: int
    vehicle_days: int
    choices: ChoicesIn
    traveller_types: TravellerTypes | None


class EstimateResult(BaseModel):
    rules_version: str
    catalogue_version: str
    as_of: date
    is_demo: bool
    destination: DestinationRef
    trip: TripEcho
    lines: list[EstimateLine]
    total: MoneyRange
    display_total: DisplayRange
    per_person: MoneyRange
    display_per_person: DisplayRange
    shared_expected: str
    individual_expected: str
    display_shared_expected: int
    display_individual_expected: int
    confidence: Confidence
    assumptions: list[Notice]
    expired: list[str]
    no_data: list[ItemRef]
    warnings: list[Notice]
    disclaimer: Bilingual


class RulesResponse(BaseModel):
    rules_version: str
    limits: dict[str, list[int] | int]
    tiers: list[R.Tier]
    units: dict[str, dict[str, str | bool]]
    categories: list[R.Category]
    season_factors: dict[str, str]
    weekend: list[str]
    confidence_weights: dict[str, str]
    authority: dict[str, str]
    thresholds: dict[str, str]
    refresh_months: dict[str, int]
    display_step: int


class PlannerDestination(BaseModel):
    id: uuid.UUID
    name: Bilingual
    region: Bilingual | None
    tiers: list[R.Tier]
    items: int
    stale_records: int
    is_demo: bool
    catalogue_version: str


class PlannerDestinationList(BaseModel):
    items: list[PlannerDestination]


class OptionTier(BaseModel):
    tier: R.Tier
    unit: R.PricingUnit
    unit_label: Bilingual
    display: DisplayRange
    source_type: PlannerSourceType
    verified_on: date
    freshness: str


class OptionItem(BaseModel):
    item_key: str
    name: Bilingual
    description: Bilingual | None
    category: R.Category
    category_label: Bilingual
    tiers: list[OptionTier]


class OptionGroup(BaseModel):
    group: str
    selection: str
    label: Bilingual
    items: list[OptionItem]


class SeasonDay(BaseModel):
    date: date
    band: R.SeasonBand
    label: Bilingual
    nationwide: bool


class OptionsResponse(BaseModel):
    destination: DestinationRef
    rules_version: str
    catalogue_version: str
    is_demo: bool
    tiers: list[R.Tier]
    groups: list[OptionGroup]
    defaults: dict[str, int | None]
    season_dates: list[SeasonDay]
    as_of: date


# ---- trip briefs ---------------------------------------------------------------------------------------------


class BriefContact(Strict):
    name: str = Field(min_length=1, max_length=80)
    phone: str | None = Field(default=None, max_length=20, pattern=r"^\+?[0-9 ()-]{6,20}$")
    note: str | None = Field(default=None, max_length=160)


class TripBriefCreate(Strict):
    title: str = Field(min_length=1, max_length=120)
    trip: EstimateRequest
    notes: str | None = Field(default=None, max_length=2000)
    contacts: list[BriefContact] = Field(default_factory=list, max_length=5)


class TripBriefUpdate(Strict):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)
    contacts: list[BriefContact] | None = Field(default=None, max_length=5)


class TripBriefSummary(BaseModel):
    id: uuid.UUID
    title: str
    destination: DestinationRef
    start_date: date
    days: int
    party: int
    tier: R.Tier
    display_total_expected: int
    display_per_person_expected: int
    confidence_label: R.ConfidenceLabel
    rules_version: str
    catalogue_version: str
    catalogue_changed: bool | None = Field(description="True when the current catalogue differs; null if it has no data now")
    is_demo: bool
    version: int
    created_at: datetime
    updated_at: datetime


class TripBriefList(BaseModel):
    items: list[TripBriefSummary]
    next_cursor: str | None


class TripBrief(TripBriefSummary):
    notes: str | None
    contacts: list[BriefContact]
    estimate: EstimateResult


class RecalculateResult(BaseModel):
    brief: TripBrief
    previous_display_total: DisplayRange
    previous_catalogue_version: str
    changed: bool
