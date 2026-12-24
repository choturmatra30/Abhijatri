"""Validate the frozen planner catalogue against sealed held-out trips (Features/Cost-Planner.md 14; E11, E12).

Usage (from backend/, after the catalogue is frozen):
    uv run python scripts/planner_validation.py trips.csv --as-of 2026-12-20 [--baseline-ppd 2400] [--json]

``trips.csv`` columns (one row per held-out trip; costs are the whole trip's actual in-scope BDT, blank when
the trip did not report that category):
    trip_id, destination, start_date, days, nights, party, tier, meals_per_day, vehicle_days,
    intercity_transport, accommodation, local_transport, activities (item keys separated by ';'),
    actual_intercity_transport, actual_accommodation, actual_food, actual_local_transport,
    actual_entry_fee, actual_guide_permit, actual_activity, actual_other

``--as-of`` is the catalogue freeze date (held-out trips may lie in the past, so the API's date window is not
applied). ``--baseline-ppd`` is the per-person per-day baseline built without the held-out trips; when it is
omitted, the baseline is the average per-person per-day expected cost of a reference trip (2 people, 3 days,
standard tier, first option in each group) over every destination in the catalogue.
``actual_other`` is never estimated: it is reported on its own and left out of the errors and the coverage (#269).
Exit code 0 when the acceptance targets are met, 1 otherwise.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CATEGORIES = ["intercity_transport", "accommodation", "food", "local_transport", "entry_fee", "guide_permit", "activity", "other"]


def _int(value: str | None, default: int | None = None) -> int | None:
    return int(value) if value not in (None, "") else default


def main() -> None:
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import Destination
    from app.planner import catalogue as C
    from app.planner import engine as E
    from app.planner import rules as R
    from app.planner import validation as V

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trips", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--baseline-ppd", type=Decimal)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    def price(cat: C.Catalogue, trip: E.TripInput, tier: R.Tier, choices: C.Choices) -> V.Prediction:
        requested = C.requested_items(cat, choices, trip.meals_per_day)
        result = E.estimate(trip, requested, cat.records_for(tier), as_of=args.as_of, season=cat.season())
        category = {i.key: i.row.category for i in cat.items}
        sums: dict[str, dict[str, Decimal]] = {"low": defaultdict(Decimal), "expected": defaultdict(Decimal), "high": defaultdict(Decimal)}
        for line in result.lines:
            for v in ("low", "expected", "high"):
                sums[v][category[line.item]] += getattr(line.cost, v)
        return V.Prediction(expected=dict(sums["expected"]), low=dict(sums["low"]), high=dict(sums["high"]))

    with SessionLocal() as session:
        by_name = {d.name_en: d for d in session.scalars(select(Destination))}
        trips, predictions = [], {}
        with args.trips.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                cat = C.load(session, by_name[row["destination"]].id)
                trip = E.TripInput(
                    start=date.fromisoformat(row["start_date"]), days=int(row["days"]), party=int(row["party"]),
                    nights=_int(row.get("nights")), meals_per_day=_int(row.get("meals_per_day"), R.DEFAULT_MEALS_PER_DAY) or 0,
                    vehicle_days=_int(row.get("vehicle_days")),
                )
                choices = C.Choices(
                    intercity_transport=row.get("intercity_transport") or None,
                    accommodation=row.get("accommodation") or None,
                    local_transport=row.get("local_transport") or None,
                    activities=tuple(a for a in (row.get("activities") or "").split(";") if a),
                )
                predictions[row["trip_id"]] = price(cat, trip, R.Tier(row["tier"]), choices)
                actual = {c: Decimal(row[f"actual_{c}"]) for c in CATEGORIES if row.get(f"actual_{c}")}
                trips.append(V.HeldOutTrip(row["trip_id"], trip.party, trip.days, actual))

        baseline = args.baseline_ppd
        if baseline is None:
            values = []
            for destination_id in C.published_destination_ids(session):
                cat = C.load(session, destination_id)
                first = {}
                for item in cat.items:
                    if item.row.selection == "choice" and item.row.choice_group not in first:
                        first[item.row.choice_group] = item.key
                ref = E.TripInput(start=args.as_of, days=3, party=2)
                pred = price(cat, ref, R.Tier.STANDARD, C.Choices(**{k: v for k, v in first.items() if k}))
                values.append(sum(pred.expected.values(), Decimal(0)) / (2 * 3))
            baseline = sum(values, Decimal(0)) / len(values)

    report = V.evaluate(trips, predictions, baseline)
    if args.json:
        print(json.dumps({
            "as_of": args.as_of.isoformat(), "baseline_per_person_day": str(baseline), "mape": str(report.mape),
            "baseline_mape": str(report.baseline_mape), "coverage": str(report.coverage), "accepted": report.accepted,
            "category_mape": {k: str(v) for k, v in report.category_mape.items()},
            "trips": [{"trip_id": r.trip_id, "actual": str(r.actual_total), "estimate": str(r.estimate_total), "low": str(r.low_total),
                       "high": str(r.high_total), "baseline": str(r.baseline_total), "error": str(r.error), "covered": r.covered,
                       "missing_categories": list(r.missing_categories), "other_not_estimated": str(r.not_estimated)} for r in report.trips],
        }, indent=2))
    else:
        print(f"{'trip':<10} {'actual':>10} {'estimate':>10} {'low':>10} {'high':>10} {'error':>7} {'baseline':>9}  covered")
        for r in report.trips:
            print(f"{r.trip_id:<10} {r.actual_total:>10.0f} {r.estimate_total:>10.0f} {r.low_total:>10.0f} {r.high_total:>10.0f} "
                  f"{r.error:>7.1%} {r.baseline_error:>9.1%}  {'yes' if r.covered else 'no'}"
                  + (f"  (not priced: {', '.join(r.missing_categories)})" if r.missing_categories else "")
                  + (f"  (other, not estimated: {r.not_estimated:.0f})" if r.not_estimated else ""))
        print(f"\nbaseline: BDT {baseline:.0f} per person per day")
        print(f"planner MAPE {report.mape:.1%} vs baseline MAPE {report.baseline_mape:.1%}: {'better' if report.beats_baseline else 'NOT better'}")
        print(f"coverage {report.coverage:.0%} (target 70%): {'met' if report.meets_coverage else 'NOT met'}")
        for category, value in report.category_mape.items():
            print(f"  {category:<20} MAPE {value:.1%}")
        other = [r for r in report.trips if r.not_estimated]
        if other:
            print(f"'other' costs (tips, water, small purchases) are never estimated and are left out of the figures above: "
                  f"BDT {sum(r.not_estimated for r in other):.0f} in {len(other)} of {len(report.trips)} trips")
        print("ACCEPTED" if report.accepted else "NOT ACCEPTED")
    raise SystemExit(0 if report.accepted else 1)


if __name__ == "__main__":
    main()
