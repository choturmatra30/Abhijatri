"""Read-only check that a deployed API shows the advisories in the seed (#176).

Production once kept October advisories after `destination_seed_content.py` had gained two December safety
notices, because nobody re-ran `scripts/seed_destinations.py`. This compares a live API with the seed and fails when:

- an advisory in the seed is missing for its destination (the re-seed was forgotten), or
- every advisory a destination shows is STALE (no safety information on that page is current).

A single STALE advisory beside a current one is reported as a warning: it is due for re-checking at its source
(the seed's own rule), which a script cannot do. Advisories added through the staff API are listed, not failed.
Only GET requests are made. Usage, from `backend/`:

    python scripts/check_production_advisories.py [--api https://abhijatri-backend.up.railway.app/api/v1]
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx

PRODUCTION_API = "https://abhijatri-backend.up.railway.app/api/v1"
DHAKA = timedelta(
    hours=6
)  # the API dates advisories in Asia/Dhaka, which has no daylight saving time


def compare(
    seed: list[dict], live: dict[str, list[dict]], today: date
) -> tuple[list[str], list[str]]:
    """(failures, warnings) for seed destinations against live advisories, keyed by English destination name.

    A seed advisory not yet in effect or already past `valid_until` on `today` is not expected: the API leaves it out."""
    failures: list[str] = []
    warnings: list[str] = []
    for destination in seed:
        name = destination["name_en"]
        if name not in live:
            failures.append(f"{name}: not published on the live API")
            continue
        shown = live[name]
        titles = {a["title_en"] for a in shown}
        for advisory in destination.get("advisories", []):
            if not advisory["effective_on"] <= today <= advisory["valid_until"]:
                continue
            if advisory["title_en"] not in titles:
                failures.append(
                    f'{name}: missing advisory "{advisory["title_en"]}" (re-run scripts/seed_destinations.py)'
                )
        seeded = {a["title_en"] for a in destination.get("advisories", [])}
        warnings += [
            f'{name}: "{a["title_en"]}" is not in the seed (added through the staff API?)'
            for a in shown
            if a["title_en"] not in seeded
        ]
        stale = [a for a in shown if a["state"] == "STALE"]
        if shown and len(stale) == len(shown):
            failures.append(
                f"{name}: every advisory is STALE; re-check {', '.join(_due(a) for a in stale)}"
            )
        else:
            warnings += [f"{name}: {_due(a)} is STALE and due for re-checking" for a in stale]
    return failures, warnings


def _due(advisory: dict) -> str:
    verified = (advisory.get("provenance") or {}).get("verified_on")
    return f'"{advisory["title_en"]}"' + (f" (verified {verified})" if verified else "")


def fetch(api: str) -> dict[str, list[dict]]:
    with httpx.Client(
        base_url=api, timeout=30, headers={"User-Agent": "abhijatri-content-check"}
    ) as client:
        listing = client.get("/destinations", params={"limit": 50})
        listing.raise_for_status()
        out: dict[str, list[dict]] = {}
        for item in listing.json()["items"]:
            detail = client.get(f"/destinations/{item['id']}")
            detail.raise_for_status()
            out[item["name_en"]] = detail.json().get("advisories", [])
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default=PRODUCTION_API)
    api = parser.parse_args().api.rstrip("/")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from destination_seed_content import DESTINATIONS  # noqa: PLC0415 - sits beside this script

    today = (datetime.now(UTC) + DHAKA).date()
    failures, warnings = compare(DESTINATIONS, fetch(api), today)
    for line in warnings:
        print(f"warn  {line}")
    for line in failures:
        print(f"FAIL  {line}")
    if failures:
        return 1
    print(
        f"ok    {api} shows every seed advisory, and no destination is left with only stale ones."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
