"""Scheduled ledger work (Features/Cost-Splitter-System-Design.md 7.2.1, 10.10, 13.8, 13.10).

The scheduler ticks every minute. Cheap, keyed jobs run every tick; the nightly invariant check and the
unsettled-balance reminders run once a day at 03:00 Asia/Dhaka (the outbox ``dedupe_key`` makes a repeated
run harmless).
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.config import get_settings
from app.ledgers import policy, service

NIGHTLY_HOUR = 3  # Asia/Dhaka


def _nightly(now: datetime) -> bool:
    local = now.astimezone(get_settings().display_tz)
    return local.hour == NIGHTLY_HOUR and local.minute == 0


def expire_corrections(session: Session, now: datetime) -> int:
    return service.expire_corrections(session, now) if policy.feature_on() else 0


def settlement_reminders(session: Session, now: datetime) -> int:
    return service.remind_settlements(session, now) if policy.feature_on() else 0


def unsettled_reminders(session: Session, now: datetime) -> int:
    return service.remind_unsettled(session, now) if policy.feature_on() and _nightly(now) else 0


def invariant_check(session: Session, now: datetime) -> int:
    """13.10 rule 4. Returns the number of ledgers that failed (logged as operations alerts)."""
    return service.check_invariants(session, now) if policy.feature_on() and _nightly(now) else 0


JOBS = [
    ("ledgers.expire_corrections", expire_corrections),
    ("ledgers.settlement_reminders", settlement_reminders),
    ("ledgers.unsettled_reminders", unsettled_reminders),
    ("ledgers.invariant_check", invariant_check),
]
