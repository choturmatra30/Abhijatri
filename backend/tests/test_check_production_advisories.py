"""The production advisory check (#176) decides from data alone; no network is used here."""

import importlib.util
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 22)


def _check():
    spec = importlib.util.spec_from_file_location(
        "check_production_advisories", ROOT / "scripts" / "check_production_advisories.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compare


def seed_advisory(
    title: str, effective_on: date = date(2026, 10, 19), valid_until: date = date(2027, 1, 19)
) -> dict:
    return {"title_en": title, "effective_on": effective_on, "valid_until": valid_until}


def live(title: str, state: str = "CURRENT") -> dict:
    return {"title_en": title, "state": state, "provenance": {"verified_on": "2026-10-19"}}


SAJEK = {
    "name_en": "Sajek Valley",
    "advisories": [seed_advisory("Sajek is closed to tourists"), seed_advisory("Escorted convoys")],
}


def test_the_reported_production_state_fails_on_the_missing_december_advisory() -> None:
    failures, _ = _check()([SAJEK], {"Sajek Valley": [live("Escorted convoys", "STALE")]}, TODAY)
    assert any('missing advisory "Sajek is closed to tourists"' in f for f in failures)
    assert any("every advisory is STALE" in f for f in failures)


def test_one_stale_advisory_beside_a_current_one_is_only_a_warning() -> None:
    failures, warnings = _check()(
        [SAJEK],
        {"Sajek Valley": [live("Sajek is closed to tourists"), live("Escorted convoys", "STALE")]},
        TODAY,
    )
    assert failures == []
    assert warnings == [
        'Sajek Valley: "Escorted convoys" (verified 2026-10-19) is STALE and due for re-checking'
    ]


def test_a_seed_advisory_outside_its_dates_is_not_expected() -> None:
    later = {
        "name_en": "Sundarbans",
        "advisories": [
            seed_advisory("Permits"),
            seed_advisory("Annual closure", date(2027, 6, 1), date(2027, 8, 31)),
        ],
    }
    failures, _ = _check()([later], {"Sundarbans": [live("Permits")]}, TODAY)
    assert failures == []


def test_a_missing_destination_and_a_staff_added_advisory_are_reported() -> None:
    failures, _ = _check()([SAJEK], {}, TODAY)
    assert failures == ["Sajek Valley: not published on the live API"]
    _, warnings = _check()(
        [SAJEK],
        {
            "Sajek Valley": [
                live("Sajek is closed to tourists"),
                live("Escorted convoys"),
                live("Landslide warning"),
            ]
        },
        TODAY,
    )
    assert any("not in the seed" in w for w in warnings)
