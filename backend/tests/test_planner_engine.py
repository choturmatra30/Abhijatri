"""E07: the rule engine (app/planner/engine.py) reproduces the frozen hand examples and the spec decisions.

Test IDs PLN-E07-01 to PLN-E07-10. No database. The oracle (tests/planner_oracle.py) shares no code with the
engine, so agreement between the two is independent evidence.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from planner_oracle import estimate as oracle_estimate

from app.planner import engine as E
from app.planner import rules as R

EXAMPLES = json.loads((Path(__file__).parent / "planner_examples.json").read_text(encoding="utf-8"))
CASES = EXAMPLES["examples"]
RANGES = ("low", "expected", "high")


def to_record(raw: dict[str, Any]) -> E.PriceRecord:
    return E.PriceRecord(
        id=raw["id"],
        item=raw["item"],
        unit=R.PricingUnit(raw["unit"]),
        source_type=R.SourceType(raw["source_type"]),
        low=raw["low"],
        expected=raw["expected"],
        high=raw["high"],
        verified_on=date.fromisoformat(raw["verified_on"]),
        valid_until=date.fromisoformat(raw["valid_until"]) if raw.get("valid_until") else None,
        capacity=raw.get("capacity"),
        basis=E.Basis(raw["basis"]) if raw.get("basis") else None,
        reports=raw.get("reports", 0),
    )


def to_trip(raw: dict[str, Any]) -> E.TripInput:
    return E.TripInput(
        start=date.fromisoformat(raw["start"]),
        days=raw["days"],
        party=raw["party"],
        nights=raw.get("nights"),
        meals_per_day=raw.get("meals_per_day", R.DEFAULT_MEALS_PER_DAY),
        vehicle_days=raw.get("vehicle_days"),
    )


def to_season(raw: dict[str, list[str]]) -> dict[date, list[R.SeasonBand]]:
    return {date.fromisoformat(k): [R.SeasonBand(b) for b in v] for k, v in raw.items()}


def run(case: dict[str, Any]) -> E.Estimate:
    records = [to_record(r) for r in case["records"]]
    requested = case.get("requested") or list(dict.fromkeys(r.item for r in records))
    return E.estimate(
        to_trip(case["trip"]),
        requested,
        records,
        as_of=date.fromisoformat(case["as_of"]),
        season=to_season(case["trip"].get("bands", {})),
    )


# PLN-E07-01
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_engine_reproduces_every_hand_example(case: dict[str, Any]) -> None:
    got, want = run(case), case["expect"]
    for key in ("total", "per_person", "display_total", "display_per_person"):
        for v in RANGES:
            assert abs(getattr(getattr(got, key), v) - Decimal(want[key][v])) < Decimal("1e-20"), (key, v)
    assert got.shared_expected == Decimal(want["shared_expected"])
    assert got.individual_expected == Decimal(want["individual_expected"])
    assert got.overall_confidence.quantize(Decimal("0.0001")) == Decimal(want["overall_confidence"])
    assert got.label.value == want["label"]
    assert list(got.expired) == want["expired"]
    assert list(got.no_data) == want["no_data"]
    assert list(got.warnings) == want["warnings"]
    assert got.rules_version == R.RULES_VERSION
    assert [(ln.item, ln.record.id, ln.quantity) for ln in got.lines] == [(e["item"], e["id"], e["q"]) for e in want["lines"]]
    for ln, e in zip(got.lines, want["lines"], strict=True):
        assert ln.sigma == Decimal(e["sigma"]), e["item"]
        for v in RANGES:
            assert getattr(ln.cost, v) == Decimal(e[v]), (e["item"], v)


# PLN-E07-02
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_engine_agrees_with_the_independent_oracle(case: dict[str, Any]) -> None:
    got, ref = run(case), oracle_estimate(case)
    assert got.total.as_dict() == ref["total"]
    assert got.overall_confidence == ref["overall_confidence"]
    assert [ln.confidence for ln in got.lines] == [ln["confidence"] for ln in ref["lines"]]


# ---- Property tests over random catalogues (PLN-E07-03) -----------------------------------------------------

AS_OF = date(2026, 11, 10)


@st.composite
def records_strategy(draw: st.DrawFn) -> list[E.PriceRecord]:
    out = []
    for i in range(draw(st.integers(min_value=1, max_value=8))):
        unit = draw(st.sampled_from(list(R.PricingUnit)))
        low = draw(st.integers(min_value=0, max_value=20_000))
        expected = draw(st.integers(min_value=low, max_value=low + 20_000))
        high = draw(st.integers(min_value=expected, max_value=expected + 20_000))
        verified = AS_OF - timedelta(days=draw(st.integers(min_value=0, max_value=800)))
        valid_until = draw(st.one_of(st.none(), st.just(verified + timedelta(days=draw(st.integers(0, 900))))))
        out.append(
            E.PriceRecord(
                id=f"r{i:02d}",
                item=draw(st.sampled_from(["a", "b", "c", "d"])),
                unit=unit,
                source_type=draw(st.sampled_from(list(R.SourceType))),
                low=low,
                expected=expected,
                high=high,
                verified_on=verified,
                valid_until=valid_until,
                capacity=draw(st.integers(min_value=1, max_value=12)) if unit in R.CAPACITY_UNITS else None,
                basis=draw(st.sampled_from(list(E.Basis))) if unit in E.BASIS_UNITS else None,
                reports=draw(st.integers(min_value=0, max_value=6)),
            )
        )
    return out


@st.composite
def trips_strategy(draw: st.DrawFn) -> E.TripInput:
    days = draw(st.integers(min_value=R.MIN_DAYS, max_value=R.MAX_DAYS))
    return E.TripInput(
        start=AS_OF + timedelta(days=draw(st.integers(min_value=0, max_value=400))),
        days=days,
        party=draw(st.integers(min_value=R.MIN_PARTY, max_value=R.MAX_PARTY)),
        nights=draw(st.integers(min_value=0, max_value=days)),
        meals_per_day=draw(st.integers(min_value=R.MIN_MEALS_PER_DAY, max_value=R.MAX_MEALS_PER_DAY)),
        vehicle_days=draw(st.integers(min_value=1, max_value=days)),
    )


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(records=records_strategy(), trip=trips_strategy(), peak_offsets=st.sets(st.integers(0, 13), max_size=4))
def test_invariants_hold_for_random_catalogues(records: list[E.PriceRecord], trip: E.TripInput, peak_offsets: set[int]) -> None:
    season = {trip.start + timedelta(days=o): [R.SeasonBand.PEAK] for o in peak_offsets}
    got = E.estimate(trip, ["a", "b", "c", "d"], records, as_of=AS_OF, season=season)
    again = E.estimate(trip, ["a", "b", "c", "d"], list(reversed(records)), as_of=AS_OF, season=season)
    assert got == again  # deterministic, independent of record order (D9)
    assert got.total.low <= got.total.expected <= got.total.high
    assert got.shared_expected + got.individual_expected == got.total.expected
    assert abs(got.per_person.expected * got.trip.party - got.total.expected) < Decimal("1e-20")
    assert Decimal(0) <= got.overall_confidence <= Decimal(1)
    for v in RANGES:
        assert getattr(got.display_total, v) % 10 == 0
        assert abs(getattr(got.display_total, v) - getattr(got.total, v)) <= 5
    assert {ln.item for ln in got.lines}.isdisjoint(got.no_data)
    assert {ln.item for ln in got.lines} | set(got.no_data) == {"a", "b", "c", "d"}
    if got.no_data:
        assert got.label is not R.ConfidenceLabel.HIGH and "incomplete" in got.warnings
    for ln in got.lines:
        assert not E.is_expired(ln.record, AS_OF)
        assert ln.cost.low <= ln.cost.expected <= ln.cost.high


# ---- Spec decisions not covered by a hand example ------------------------------------------------------------


def _rec(**kw: Any) -> E.PriceRecord:
    base: dict[str, Any] = {
        "id": "x",
        "item": "x",
        "unit": R.PricingUnit.PER_ROOM,
        "source_type": R.SourceType.COMMUNITY_REPORT,
        "low": 1000,
        "expected": 1000,
        "high": 1000,
        "verified_on": date(2026, 11, 1),
        "capacity": 2,
        "reports": 3,
    }
    base.update(kw)
    return E.PriceRecord(**base)


# PLN-E07-04 (D13): a night takes the factor of its check-in date: Thursday night is regular, Friday night weekend.
def test_night_uses_the_check_in_date() -> None:
    trip = E.TripInput(start=date(2026, 11, 12), days=3, party=2, nights=2)  # Thu, Fri
    got = E.estimate(trip, ["x"], [_rec()], as_of=date(2026, 11, 10))
    assert got.lines[0].sigma == Decimal("2.15")


# PLN-E07-05 (D11): bands never stack; the highest wins and is reported.
def test_highest_band_wins_and_bands_do_not_stack() -> None:
    friday = date(2026, 11, 13)
    trip = E.TripInput(start=friday, days=2, party=2, nights=1)
    season = {friday: [R.SeasonBand.PUBLIC_HOLIDAY, R.SeasonBand.PEAK]}
    got = E.estimate(trip, ["x"], [_rec()], as_of=date(2026, 11, 10), season=season)
    assert got.lines[0].sigma == Decimal("1.30")
    assert got.bands_used == (R.SeasonBand.PEAK,)


# PLN-E07-06 (D14): valid today, but not on the trip: used, with a warning.
def test_validity_ending_before_the_trip_warns() -> None:
    trip = E.TripInput(start=date(2026, 12, 20), days=2, party=2)
    rec = _rec(valid_until=date(2026, 12, 1))
    got = E.estimate(trip, ["x"], [rec], as_of=date(2026, 11, 10))
    assert got.lines and "validity_before_trip:x" in got.warnings


# PLN-E07-07: staleness follows calendar months, 12 for official and 3 for the rest, against as_of.
@pytest.mark.parametrize(
    ("source", "verified", "stale"),
    [
        (R.SourceType.COMMUNITY_REPORT, date(2026, 8, 10), False),  # exactly 3 months: still fresh
        (R.SourceType.COMMUNITY_REPORT, date(2026, 8, 9), True),
        (R.SourceType.OFFICIAL, date(2025, 11, 10), False),
        (R.SourceType.OFFICIAL, date(2025, 11, 9), True),
    ],
)
def test_staleness_boundaries(source: R.SourceType, verified: date, stale: bool) -> None:
    assert E.is_stale(_rec(source_type=source, verified_on=verified), date(2026, 11, 10)) is stale


def test_month_arithmetic_clamps_to_the_last_day() -> None:
    assert E.add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert E.add_months(date(2027, 11, 30), 3) == date(2028, 2, 29)


# PLN-E07-08: every limit in section 3 is enforced, all problems reported together.
@pytest.mark.parametrize(
    ("trip", "fields"),
    [
        (E.TripInput(start=date(2026, 12, 1), days=0, party=1), {"days"}),
        (E.TripInput(start=date(2026, 12, 1), days=15, party=1), {"days"}),
        (E.TripInput(start=date(2026, 12, 1), days=2, party=0), {"party"}),
        (E.TripInput(start=date(2026, 12, 1), days=2, party=31), {"party"}),
        (E.TripInput(start=date(2026, 12, 1), days=2, party=2, nights=3), {"nights"}),
        (E.TripInput(start=date(2026, 12, 1), days=2, party=2, meals_per_day=4), {"meals_per_day"}),
        (E.TripInput(start=date(2026, 12, 1), days=2, party=2, vehicle_days=3), {"vehicle_days"}),
        (E.TripInput(start=date(2026, 12, 1), days=0, party=0, meals_per_day=-1), {"days", "party", "meals_per_day"}),
    ],
)
def test_input_limits(trip: E.TripInput, fields: set[str]) -> None:
    with pytest.raises(E.InvalidTrip) as error:
        E.estimate(trip, ["x"], [_rec()], as_of=date(2026, 11, 10))
    assert {p.field for p in error.value.problems} == fields


def test_defaults_fill_nights_and_vehicle_days() -> None:
    got = E.normalise_trip(E.TripInput(start=date(2026, 12, 1), days=4, party=2))
    assert (got.nights, got.vehicle_days, got.meals_per_day) == (3, 4, 3)


# PLN-E07-09: the record contract (section 4) is enforced even if a bad row reached the engine.
@pytest.mark.parametrize(
    "bad",
    [
        {"low": 2000, "expected": 1000, "high": 3000},
        {"low": -1},
        {"capacity": None},
        {"capacity": 0},
        {"unit": R.PricingUnit.PER_GROUP, "basis": None},
        {"reports": -1},
    ],
)
def test_record_contract(bad: dict[str, Any]) -> None:
    with pytest.raises(E.InvalidRecord):
        E.check_record(_rec(**bad))


# PLN-E07-10: an item requested twice is priced once; zero meals keep the line at 0.
def test_duplicates_and_zero_periods() -> None:
    trip = E.TripInput(start=date(2026, 12, 1), days=2, party=2, meals_per_day=0)
    meal = _rec(id="m", item="m", unit=R.PricingUnit.PER_MEAL, capacity=None)
    got = E.estimate(trip, ["m", "m"], [meal], as_of=date(2026, 11, 10))
    assert len(got.lines) == 1 and got.lines[0].cost.expected == 0 and got.total.expected == 0
    assert got.label is R.ConfidenceLabel.LOW and got.overall_confidence == 0  # D6: nothing priced
