"""Cost planner rule engine (Gantt E07; ``Features/Cost-Planner.md`` sections 3 to 12).

A pure, deterministic calculation: plain data in, an ``Estimate`` out. No database, web or network import
(``tests/test_planner_rules.py`` checks this), so the same code serves the API, saved trip briefs, the
validation script and the tests. All arithmetic is exact ``Decimal``; nothing is rounded until the display
values are produced (D3).

The engine does not choose which items a trip needs or which tier applies: the caller (``catalogue.py``)
passes the requested item keys and the records of the chosen tier only (no tier fallback, D8).
"""

from __future__ import annotations

import calendar as _calendar
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import Enum

from app.planner import rules as R

ZERO = Decimal(0)
ONE = Decimal(1)


class Basis(str, Enum):
    """What a ``per_group`` or ``per_day_night`` record is charged over (D10)."""

    DAY = "day"
    NIGHT = "night"
    TRIP = "trip"


# Units whose record must state a basis (D10).
BASIS_UNITS = frozenset(u for u, rule in R.UNIT_RULES.items() if rule.period is R.Period.CHOSEN)

# Warning codes (machine-readable; bilingual text lives in texts.py).
WARN_STALE = "stale"  # "stale:<record id>"
WARN_VALIDITY = "validity_before_trip"  # "validity_before_trip:<record id>" (D14)
WARN_INCOMPLETE = "incomplete"
WARN_LOW_CONFIDENCE = "low_confidence"


# ---------------------------------------------------------------------------------------------------------
# Inputs


@dataclass(frozen=True)
class PriceRecord:
    """One catalogue price record (Cost-Planner.md 4). ``id`` is compared as text for the final tie-break."""

    id: str
    item: str
    unit: R.PricingUnit
    source_type: R.SourceType
    low: int
    expected: int
    high: int
    verified_on: date
    valid_until: date | None = None
    capacity: int | None = None
    basis: Basis | None = None
    reports: int = 0


@dataclass(frozen=True)
class TripInput:
    """The traveller's trip (Cost-Planner.md 3). ``nights`` defaults to ``days - 1``; ``vehicle_days`` to ``days``."""

    start: date
    days: int
    party: int
    nights: int | None = None
    meals_per_day: int = R.DEFAULT_MEALS_PER_DAY
    vehicle_days: int | None = None


@dataclass(frozen=True)
class FieldProblem:
    field: str
    code: str  # "out_of_range", "required", "inconsistent"
    limits: tuple[int, int] | None = None


class InvalidTrip(ValueError):
    """The trip breaks a limit in section 3. The API maps it to a 422 with field errors."""

    def __init__(self, problems: Sequence[FieldProblem]) -> None:
        super().__init__(", ".join(f"{p.field}:{p.code}" for p in problems))
        self.problems = tuple(problems)


class InvalidRecord(ValueError):
    """A price record breaks the contract in section 4 (the catalogue should never let one through)."""

    def __init__(self, record_id: str, problem: str) -> None:
        super().__init__(f"{record_id}: {problem}")
        self.record_id = record_id
        self.problem = problem


# Season bands that come from catalogue data (peak and public holidays) for each date. Weekend is derived.
SeasonCalendar = Mapping[date, Iterable[R.SeasonBand]]


# ---------------------------------------------------------------------------------------------------------
# Outputs


@dataclass(frozen=True)
class Range:
    low: Decimal
    expected: Decimal
    high: Decimal

    def map(self, fn) -> Range:  # type: ignore[no-untyped-def]
        return Range(fn(self.low), fn(self.expected), fn(self.high))

    def as_dict(self) -> dict[str, Decimal]:
        return {"low": self.low, "expected": self.expected, "high": self.high}


@dataclass(frozen=True)
class Line:
    item: str
    record: PriceRecord
    quantity: int
    sigma: Decimal  # sum of season factors over the chargeable periods
    cost: Range  # unrounded
    shared: bool
    stale: bool
    confidence: Decimal
    components: Mapping[str, Decimal]  # A, F, R, G


@dataclass(frozen=True)
class NormalTrip:
    start: date
    days: int
    nights: int
    party: int
    meals_per_day: int
    vehicle_days: int

    @property
    def end(self) -> date:
        return self.start + timedelta(days=self.days - 1)


@dataclass(frozen=True)
class Estimate:
    rules_version: str
    as_of: date
    trip: NormalTrip
    lines: tuple[Line, ...]
    total: Range
    per_person: Range
    display_total: Range
    display_per_person: Range
    shared_expected: Decimal
    individual_expected: Decimal
    overall_confidence: Decimal
    label: R.ConfidenceLabel
    expired: tuple[str, ...]
    no_data: tuple[str, ...]
    warnings: tuple[str, ...]
    bands_used: tuple[R.SeasonBand, ...] = field(default=())


# ---------------------------------------------------------------------------------------------------------
# Rules


def normalise_trip(trip: TripInput) -> NormalTrip:
    """Validate the inputs against section 3 and fill the defaults. Every problem is reported at once."""
    problems: list[FieldProblem] = []

    def bounded(name: str, value: int | None, low: int, high: int) -> None:
        if value is None or not low <= value <= high:
            problems.append(FieldProblem(name, "out_of_range", (low, high)))

    bounded("party", trip.party, R.MIN_PARTY, R.MAX_PARTY)
    bounded("days", trip.days, R.MIN_DAYS, R.MAX_DAYS)
    bounded("meals_per_day", trip.meals_per_day, R.MIN_MEALS_PER_DAY, R.MAX_MEALS_PER_DAY)
    days_ok = isinstance(trip.days, int) and R.MIN_DAYS <= trip.days <= R.MAX_DAYS
    nights = trip.nights if trip.nights is not None else (trip.days - 1 if days_ok else None)
    vehicle_days = trip.vehicle_days if trip.vehicle_days is not None else (trip.days if days_ok else None)
    if days_ok:
        bounded("nights", nights, 0, trip.days)
        bounded("vehicle_days", vehicle_days, 1, trip.days)
    if problems:
        raise InvalidTrip(problems)
    assert nights is not None and vehicle_days is not None
    return NormalTrip(trip.start, trip.days, nights, trip.party, trip.meals_per_day, vehicle_days)


def check_record(record: PriceRecord) -> None:
    """Section 4: the contract every record must meet before it can be priced."""
    if min(record.low, record.expected, record.high) < 0:
        raise InvalidRecord(record.id, "negative amount")
    if not record.low <= record.expected <= record.high:
        raise InvalidRecord(record.id, "low <= expected <= high does not hold")
    if record.unit in R.CAPACITY_UNITS and (record.capacity is None or record.capacity < 1):
        raise InvalidRecord(record.id, "capacity >= 1 is required for this unit")
    if record.unit in BASIS_UNITS and record.basis is None:
        raise InvalidRecord(record.id, "basis is required for this unit")
    if record.reports < 0:
        raise InvalidRecord(record.id, "reports cannot be negative")


def add_months(day: date, months: int) -> date:
    """Calendar-month arithmetic that clamps to the month's last day (31 Jan + 1 month = 28/29 Feb)."""
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    return date(year, month, min(day.day, _calendar.monthrange(year, month)[1]))


def is_expired(record: PriceRecord, as_of: date) -> bool:
    return record.valid_until is not None and record.valid_until < as_of  # D14: against as_of


def is_stale(record: PriceRecord, as_of: date) -> bool:
    months = R.REFRESH_MONTHS_OFFICIAL if record.source_type is R.SourceType.OFFICIAL else R.REFRESH_MONTHS_OTHER
    return add_months(record.verified_on, months) < as_of


def choose_record(candidates: Sequence[PriceRecord], as_of: date) -> PriceRecord | None:
    """D9: not expired; fresh before stale; higher authority; newer ``verified_on``; lower id."""
    live = [r for r in candidates if not is_expired(r, as_of)]
    if not live:
        return None
    return min(
        live,
        key=lambda r: (is_stale(r, as_of), -R.AUTHORITY[r.source_type], -r.verified_on.toordinal(), r.id),
    )


def bands_on(day: date, season: SeasonCalendar) -> set[R.SeasonBand]:
    bands = {R.SeasonBand.REGULAR}
    if day.weekday() in R.WEEKEND_WEEKDAYS:
        bands.add(R.SeasonBand.WEEKEND)
    bands.update(season.get(day, ()))
    return bands


def season_factor(day: date, season: SeasonCalendar) -> tuple[Decimal, R.SeasonBand]:
    """The highest factor that applies (D11): bands never stack. Returns the factor and its band."""
    band = max(bands_on(day, season), key=lambda b: (R.SEASON_FACTORS[b], b.value))
    return R.SEASON_FACTORS[band], band


def _periods(record: PriceRecord, rule: R.UnitRule, trip: NormalTrip) -> tuple[list[date], int]:
    """The dates whose factor is summed, and a multiplier (meals per day). D13: a night uses its check-in date."""
    days = [trip.start + timedelta(days=i) for i in range(trip.days)]
    nights = [trip.start + timedelta(days=i) for i in range(trip.nights)]
    match rule.period:
        case R.Period.ONCE:
            return [], 1
        case R.Period.NIGHTS:
            return nights, 1
        case R.Period.DAYS:
            return days[: trip.vehicle_days], 1
        case R.Period.MEALS:
            return days, trip.meals_per_day
        case R.Period.CHOSEN:
            if record.basis is Basis.TRIP:
                return [], 1
            return (nights if record.basis is Basis.NIGHT else days), 1
    raise AssertionError(rule.period)  # pragma: no cover


def _sigma(record: PriceRecord, rule: R.UnitRule, trip: NormalTrip, season: SeasonCalendar) -> tuple[Decimal, set[R.SeasonBand]]:
    dates, multiplier = _periods(record, rule, trip)
    if rule.period is R.Period.ONCE or (rule.period is R.Period.CHOSEN and record.basis is Basis.TRIP):
        return ONE, set()  # one occurrence at factor 1.00
    # Official records are never season-scaled (section 5); neither are units that are not season-scaled.
    scaled = rule.season_scaled and record.source_type is not R.SourceType.OFFICIAL
    used: set[R.SeasonBand] = set()
    total = ZERO
    for day in dates:
        if scaled:
            factor, band = season_factor(day, season)
            used.add(band)
            total += factor
        else:
            total += ONE
    return total * multiplier, used


def _quantity(record: PriceRecord, rule: R.UnitRule, party: int) -> int:
    match rule.quantity:
        case R.Quantity.ELIGIBLE:
            return party  # n_e = n in v1 (D2)
        case R.Quantity.CEILING:
            assert record.capacity is not None
            return math.ceil(party / record.capacity)
        case R.Quantity.ONE:
            return 1
    raise AssertionError(rule.quantity)  # pragma: no cover


def agreement(record: PriceRecord) -> Decimal:
    low, exp, high = Decimal(record.low), Decimal(record.expected), Decimal(record.high)
    if exp == 0:
        return ONE if low == high else ZERO  # D4
    return max(ZERO, ONE - (high - low) / (2 * exp))


def line_confidence(record: PriceRecord, stale: bool) -> tuple[Decimal, dict[str, Decimal]]:
    """Section 9: C = 0.35 A + 0.25 F + 0.20 R + 0.20 G."""
    a = R.AUTHORITY[record.source_type]
    f = R.FRESHNESS_STALE if stale else R.FRESHNESS_FRESH
    r = ONE if record.source_type is R.SourceType.OFFICIAL else min(Decimal(record.reports) / R.REPORTS_FOR_FULL_SCORE, ONE)  # D5
    g = agreement(record)
    score = R.W_AUTHORITY * a + R.W_FRESHNESS * f + R.W_REPORTS * r + R.W_AGREEMENT * g
    return score, {"authority": a, "freshness": f, "reports": r, "agreement": g}


def label_for(score: Decimal) -> R.ConfidenceLabel:
    if score >= R.HIGH_THRESHOLD:
        return R.ConfidenceLabel.HIGH
    if score >= R.MEDIUM_THRESHOLD:
        return R.ConfidenceLabel.MEDIUM
    return R.ConfidenceLabel.LOW


def display(value: Decimal) -> Decimal:
    """Nearest BDT 10, halves up (section 8). Display only; never fed back into a calculation."""
    return (value / R.DISPLAY_STEP).quantize(ONE, rounding=R.DISPLAY_ROUNDING) * R.DISPLAY_STEP


# ---------------------------------------------------------------------------------------------------------
# The calculation (section 7)


def estimate(
    trip: TripInput,
    requested: Sequence[str],
    records: Sequence[PriceRecord],
    *,
    as_of: date,
    season: SeasonCalendar | None = None,
) -> Estimate:
    """Price ``requested`` items for ``trip`` from ``records`` (one tier only), as of ``as_of``."""
    normal = normalise_trip(trip)  # step 1
    calendar_ = season or {}
    by_item: dict[str, list[PriceRecord]] = {}
    for record in records:
        check_record(record)
        by_item.setdefault(record.item, []).append(record)

    lines: list[Line] = []
    expired: list[str] = []
    no_data: list[str] = []
    warnings: list[str] = []
    bands_used: set[R.SeasonBand] = set()
    seen: set[str] = set()
    for item in requested:
        if item in seen:  # an item is priced once even if it is requested twice
            continue
        seen.add(item)
        candidates = by_item.get(item, [])
        expired.extend(r.id for r in candidates if is_expired(r, as_of))  # step 2
        chosen = choose_record(candidates, as_of)  # step 3
        if chosen is None:
            no_data.append(item)  # D7: never priced at 0 silently
            continue
        rule = R.UNIT_RULES[chosen.unit]
        quantity = _quantity(chosen, rule, normal.party)  # step 4
        sigma, used = _sigma(chosen, rule, normal, calendar_)
        bands_used |= used
        stale = is_stale(chosen, as_of)
        if stale:
            warnings.append(f"{WARN_STALE}:{chosen.id}")
        if chosen.valid_until is not None and chosen.valid_until < normal.start:
            warnings.append(f"{WARN_VALIDITY}:{chosen.id}")  # D14: still valid today, not on the trip
        factor = quantity * sigma
        cost = Range(chosen.low * factor, chosen.expected * factor, chosen.high * factor)  # step 5
        score, components = line_confidence(chosen, stale)
        lines.append(Line(item, chosen, quantity, sigma, cost, rule.shared, stale, score, components))

    total = Range(  # step 7
        sum((ln.cost.low for ln in lines), ZERO),
        sum((ln.cost.expected for ln in lines), ZERO),
        sum((ln.cost.high for ln in lines), ZERO),
    )
    shared = sum((ln.cost.expected for ln in lines if ln.shared), ZERO)  # step 6
    per_person = total.map(lambda v: v / normal.party)
    weight = total.expected
    overall = sum((ln.cost.expected * ln.confidence for ln in lines), ZERO) / weight if weight else ZERO  # D6
    label = label_for(overall)  # step 8
    if no_data:
        warnings.append(WARN_INCOMPLETE)
        if label is R.ConfidenceLabel.HIGH:
            label = R.ConfidenceLabel.MEDIUM  # D7: an incomplete estimate is never High
    if label is R.ConfidenceLabel.LOW:
        warnings.append(WARN_LOW_CONFIDENCE)

    return Estimate(  # step 9
        rules_version=R.RULES_VERSION,
        as_of=as_of,
        trip=normal,
        lines=tuple(lines),
        total=total,
        per_person=per_person,
        display_total=total.map(display),
        display_per_person=per_person.map(display),
        shared_expected=shared,
        individual_expected=total.expected - shared,
        overall_confidence=overall,
        label=label,
        expired=tuple(sorted(set(expired))),
        no_data=tuple(sorted(no_data)),
        warnings=tuple(sorted(warnings)),
        bands_used=tuple(sorted(bands_used - {R.SeasonBand.REGULAR}, key=lambda b: b.value)),
    )
