"""Accuracy validation of the planner against held-out trips (Features/Cost-Planner.md 14; Gantt E11, E12).

Pure arithmetic, no database: ``scripts/planner_validation.py`` prices each sealed trip with the frozen
catalogue and passes the results here.

- Per trip and per category: absolute percentage error ``|E - A| / A`` (categories with an actual cost only).
- Total: the in-scope total, i.e. the categories the trip reported, compared with the estimate of the same
  categories.
- ``other`` (tips, water, small purchases) is never estimated, so it is left out of the total, the errors and the
  coverage, and reported on its own (#269, Docs/Decisions.md).
- MAPE: mean of the per-trip total errors. Coverage: share of trips whose actual in-scope total lies inside
  the estimate's ``[low, high]`` for those categories.
- Baseline: one average per-person per-day cost x n x d, built **without** the held-out trips.
- Acceptance (section 14): planner MAPE below the baseline MAPE, and coverage of at least 7 of 10 trips.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

COVERAGE_TARGET = Decimal("0.7")
NOT_ESTIMATED = frozenset({"other"})  # #269


@dataclass(frozen=True)
class Prediction:
    """The estimate of one trip, split by category (exact, unrounded)."""

    expected: Mapping[str, Decimal]
    low: Mapping[str, Decimal]
    high: Mapping[str, Decimal]


@dataclass(frozen=True)
class HeldOutTrip:
    trip_id: str
    party: int
    days: int
    actual: Mapping[str, Decimal]  # category -> actual in-scope cost, whole trip


@dataclass(frozen=True)
class TripResult:
    trip_id: str
    actual_total: Decimal
    estimate_total: Decimal
    low_total: Decimal
    high_total: Decimal
    baseline_total: Decimal
    error: Decimal
    baseline_error: Decimal
    covered: bool
    category_errors: dict[str, Decimal]
    missing_categories: tuple[str, ...]  # reported by the traveller, not priced by the planner
    not_estimated: Decimal = Decimal(0)  # reported spending in NOT_ESTIMATED categories, outside every figure above


@dataclass(frozen=True)
class Report:
    trips: tuple[TripResult, ...]
    mape: Decimal
    baseline_mape: Decimal
    coverage: Decimal
    category_mape: dict[str, Decimal] = field(default_factory=dict)

    @property
    def beats_baseline(self) -> bool:
        return self.mape < self.baseline_mape

    @property
    def meets_coverage(self) -> bool:
        return self.coverage >= COVERAGE_TARGET

    @property
    def accepted(self) -> bool:
        return self.beats_baseline and self.meets_coverage


def ape(estimate: Decimal, actual: Decimal) -> Decimal:
    if actual <= 0:
        raise ValueError("actual cost must be positive")
    return abs(estimate - actual) / actual


def evaluate(trips: Sequence[HeldOutTrip], predictions: Mapping[str, Prediction], baseline_per_person_day: Decimal) -> Report:
    if not trips:
        raise ValueError("no held-out trips")
    results = []
    by_category: dict[str, list[Decimal]] = {}
    for trip in trips:
        pred = predictions[trip.trip_id]
        scope = [c for c, a in trip.actual.items() if a > 0 and c not in NOT_ESTIMATED]
        if not scope:
            raise ValueError(f"{trip.trip_id}: no cost to compare (only 'other', or nothing, was reported)")
        actual = sum((trip.actual[c] for c in scope), Decimal(0))
        estimate = sum((pred.expected.get(c, Decimal(0)) for c in scope), Decimal(0))
        low = sum((pred.low.get(c, Decimal(0)) for c in scope), Decimal(0))
        high = sum((pred.high.get(c, Decimal(0)) for c in scope), Decimal(0))
        baseline = baseline_per_person_day * trip.party * trip.days
        category_errors = {}
        for c in scope:
            if c in pred.expected:
                category_errors[c] = ape(pred.expected[c], trip.actual[c])
                by_category.setdefault(c, []).append(category_errors[c])
        results.append(
            TripResult(
                trip_id=trip.trip_id,
                actual_total=actual,
                estimate_total=estimate,
                low_total=low,
                high_total=high,
                baseline_total=baseline,
                error=ape(estimate, actual),
                baseline_error=ape(baseline, actual),
                covered=low <= actual <= high,
                category_errors=category_errors,
                missing_categories=tuple(sorted(c for c in scope if c not in pred.expected)),
                not_estimated=sum((a for c, a in trip.actual.items() if c in NOT_ESTIMATED and a > 0), Decimal(0)),
            )
        )
    n = Decimal(len(results))
    return Report(
        trips=tuple(results),
        mape=sum((r.error for r in results), Decimal(0)) / n,
        baseline_mape=sum((r.baseline_error for r in results), Decimal(0)) / n,
        coverage=Decimal(sum(r.covered for r in results)) / n,
        category_mape={c: sum(v, Decimal(0)) / len(v) for c, v in sorted(by_category.items())},
    )
