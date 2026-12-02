"""Load cost planner prices (Gantt E02 to E05 research files, or demo data for testing).

Usage (from backend/):
    uv run python scripts/seed_planner.py                    # every research file in scripts/planner_seed/
    uv run python scripts/seed_planner.py path/to/file.json  # specific files
    uv run python scripts/seed_planner.py --demo             # demo prices for all five destinations
    uv run python scripts/seed_planner.py --validate-only    # check files, write nothing
    uv run python scripts/seed_planner.py --remove-demo      # retire demo prices before real data goes live

Run ``scripts/seed_destinations.py`` first: prices are linked to destinations by English name.
Research files load into production only with --force. Demo data never loads in production.
The format is described in ``app/planner/seed.py``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SEED_DIR = Path(__file__).resolve().parent / "planner_seed"
DEMO_FILE = SEED_DIR / "demo.json"


def main() -> None:
    from app.config import get_settings
    from app.db import SessionLocal
    from app.planner import seed
    from app.planner.service import today

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    unknown = flags - {"--demo", "--validate-only", "--remove-demo", "--force"}
    if unknown:
        raise SystemExit(f"unknown option: {', '.join(sorted(unknown))}")
    production = get_settings().is_production

    if "--remove-demo" in flags:
        if "--validate-only" in flags:
            raise SystemExit("--remove-demo writes; it cannot be combined with --validate-only")
        with SessionLocal() as session:
            counts = seed.remove_demo(session)
            session.commit()
        print(f"demo data removed: {counts}")
        return

    if "--demo" in flags:
        paths = [DEMO_FILE]
    elif args:
        paths = [Path(a) for a in args]
    else:
        paths = sorted(p for p in SEED_DIR.glob("*.json") if p.name != DEMO_FILE.name)

    problems: list[str] = []
    parsed = []
    for path in paths:
        try:
            parsed.append((path, seed.read(path, today=today())))
        except seed.SeedError as error:
            problems += error.problems
    if problems:
        raise SystemExit("seed files are not valid:\n  " + "\n  ".join(problems))
    total_records = sum(len(i.records) for _, f in parsed for d in f.destinations for i in d.items)
    print(f"{len(parsed)} file(s) valid, {total_records} price record(s)")
    if "--validate-only" in flags:
        return

    if production and "--force" not in flags and not any(f.is_demo for _, f in parsed):
        raise SystemExit("Refusing to seed a production database without --force")
    with SessionLocal() as session:
        try:
            for path, data in parsed:
                counts = seed.load(session, data, production=production)
                print(f"{path.name}: {counts or 'nothing to change'}")
            session.commit()
        except seed.SeedError as error:
            session.rollback()
            raise SystemExit("\n".join(error.problems)) from error


if __name__ == "__main__":
    main()
