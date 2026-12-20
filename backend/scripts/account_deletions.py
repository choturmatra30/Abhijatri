"""Delete again the accounts that a database restore brings back (Docs/Testing/Security.md 3.6).

A restore to an earlier time brings back every account deleted after that time, with its Supabase sign-in account,
because both live in the restored database. So the list of deleted accounts has to be saved before the restore, from
the live database, and applied to the restored one before it serves requests:

    uv run python scripts/account_deletions.py export deletions.json      # 1. before the restore, live database
    uv run python scripts/account_deletions.py reapply deletions.json     # 2. after the restore: dry run, shows the plan
    uv run python scripts/account_deletions.py reapply deletions.json --commit

The file holds account ids and deletion times only, no personal data. Keep it with the backup records, not in the
repository. The database is the one in ``DATABASE_URL``. Each account is handled in its own transaction, so running
it again is safe. The scheduler then deletes the sign-in accounts and stored files (job ``account_deletion``).
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FORMAT = "abhijatri-account-deletions/1"


def export(session: Any, out: Path) -> int:
    from sqlalchemy import select

    from app.accounts.models import AccountDeletion

    rows = session.execute(select(AccountDeletion.user_id, AccountDeletion.deleted_at).order_by(AccountDeletion.deleted_at, AccountDeletion.user_id)).all()
    document = {
        "format": FORMAT,
        "exported_at": datetime.now(UTC).isoformat(),
        "deletions": [{"user_id": str(user_id), "deleted_at": deleted_at.isoformat()} for user_id, deleted_at in rows],
    }
    out.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    return len(rows)


def read(path: Path) -> list[tuple[uuid.UUID, datetime]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("format") != FORMAT:
        raise SystemExit(f"{path} is not an export of this script")
    found = []
    for item in document["deletions"]:
        moment = datetime.fromisoformat(item["deleted_at"])
        if moment.tzinfo is None:
            raise SystemExit(f"deletion time without a time zone: {item['deleted_at']}")
        found.append((uuid.UUID(item["user_id"]), moment))
    return found


def reapply(sessions: Any, deletions: list[tuple[uuid.UUID, datetime]], *, commit: bool) -> Counter[str]:
    from app.accounts import service

    outcomes: Counter[str] = Counter()
    for user_id, deleted_at in deletions:
        with sessions() as session:
            outcomes[service.reapply(session, user_id, deleted_at)] += 1
            if commit:
                session.commit()
            else:
                session.rollback()
    return outcomes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export", help="save the list of deleted accounts (run on the live database)").add_argument("file", type=Path)
    again = commands.add_parser("reapply", help="delete those accounts again (run on the restored database)")
    again.add_argument("file", type=Path)
    again.add_argument("--commit", action="store_true", help="write the changes; without it nothing is changed")
    args = parser.parse_args(argv)

    from app.db import SessionLocal

    if args.command == "export":
        if args.file.exists():
            raise SystemExit(f"{args.file} exists; choose a new name so an earlier export is not lost")
        with SessionLocal() as session:
            count = export(session, args.file)
        print(f"saved {count} deleted accounts to {args.file}")
        return 0
    outcomes = reapply(SessionLocal, read(args.file), commit=args.commit)
    summary = ", ".join(f"{name} {outcomes[name]}" for name in ("erased", "requeued", "recorded"))
    print(f"{'done' if args.commit else 'dry run, nothing changed'}: {summary}")
    if not args.commit:
        print("run again with --commit to apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
