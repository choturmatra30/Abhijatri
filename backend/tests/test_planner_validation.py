"""E11/E12: the accuracy metrics of Features/Cost-Planner.md 14 (app/planner/validation.py). PLN-VAL-01 to 03."""

from decimal import Decimal

import pytest

from app.planner import validation as V

D = Decimal


def pred(expected: dict[str, int], spread: int = 20) -> V.Prediction:
    return V.Prediction(
        expected={k: D(v) for k, v in expected.items()},
        low={k: D(v) * (100 - spread) / 100 for k, v in expected.items()},
        high={k: D(v) * (100 + spread) / 100 for k, v in expected.items()},
    )


# PLN-VAL-01: errors, coverage and baseline worked by hand.
def test_metrics_by_hand() -> None:
    trips = [
        V.HeldOutTrip("T1", party=2, days=3, actual={"accommodation": D(6000), "food": D(3000)}),
        V.HeldOutTrip("T2", party=4, days=2, actual={"accommodation": D(10000), "food": D(0), "activity": D(2000)}),
    ]
    predictions = {
        "T1": pred({"accommodation": 6600, "food": 2700, "intercity_transport": 4000}),  # transport not in scope for T1
        "T2": pred({"accommodation": 8000}),  # activity not priced
    }
    report = V.evaluate(trips, predictions, baseline_per_person_day=D(1500))
    t1, t2 = report.trips
    assert (t1.actual_total, t1.estimate_total) == (D(9000), D(9300))  # in-scope categories only
    assert t1.error == D(300) / D(9000) and t1.covered  # 7,440 <= 9,000 <= 11,160
    assert t1.category_errors == {"accommodation": D("0.1"), "food": D("0.1")}
    assert (t2.actual_total, t2.estimate_total, t2.missing_categories) == (D(12000), D(8000), ("activity",))
    assert not t2.covered  # high 9,600 < 12,000
    assert t1.baseline_total == D(9000) and t2.baseline_total == D(12000)  # 1,500 x n x d
    assert report.baseline_mape == 0 and report.coverage == D("0.5")
    assert report.mape == (D(300) / D(9000) + D(4000) / D(12000)) / 2
    assert not report.accepted and not report.beats_baseline


# PLN-VAL-02: the acceptance rule needs both a better MAPE than the baseline and 70% coverage.
def test_acceptance_rule() -> None:
    trips = [V.HeldOutTrip(f"T{i}", 2, 2, {"food": D(1000)}) for i in range(10)]
    good = {f"T{i}": pred({"food": 1000 if i < 7 else 1500}, spread=10) for i in range(10)}
    report = V.evaluate(trips, good, baseline_per_person_day=D(375))  # 375 x 2 people x 2 days = 1,500: 50% off every trip
    assert report.coverage == D("0.7") and report.beats_baseline and report.accepted
    bad = {f"T{i}": pred({"food": 1000 if i < 6 else 1500}, spread=10) for i in range(10)}
    assert not V.evaluate(trips, bad, baseline_per_person_day=D(375)).accepted  # 60% coverage


# PLN-VAL-04 (#269): "other" is never estimated, so it changes no figure and is reported on its own.
def test_other_is_left_out_and_reported() -> None:
    plain = V.HeldOutTrip("T1", party=2, days=3, actual={"food": D(3000)})
    tips = V.HeldOutTrip("T1", party=2, days=3, actual={"food": D(3000), "other": D(5000)})
    prediction = {"T1": pred({"food": 3000})}
    without, with_other = V.evaluate([plain], prediction, D(400)), V.evaluate([tips], prediction, D(400))
    assert with_other.trips[0].covered and with_other.trips[0].missing_categories == ()
    assert with_other.trips[0].not_estimated == D(5000) and without.trips[0].not_estimated == 0
    assert (with_other.mape, with_other.coverage, with_other.baseline_mape) == (without.mape, without.coverage, without.baseline_mape)
    with pytest.raises(ValueError, match="only 'other'"):
        V.evaluate([V.HeldOutTrip("T1", 2, 3, {"other": D(10)})], prediction, D(400))


# PLN-VAL-03
def test_invalid_input() -> None:
    with pytest.raises(ValueError):
        V.evaluate([], {}, D(1))
    with pytest.raises(ValueError):
        V.ape(D(1), D(0))
