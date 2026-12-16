"""The ledger event feed (Features/Cost-Splitter-System-Design.md 10.11, 12.11).

Every write appends one ``ledger_events`` row under the ledger lock and moves ``ledgers.seq`` on by one, so
the feed is totally ordered per ledger and a device can ask for "everything after seq 57".
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.ledgers.models import Ledger, LedgerEvent, utcnow


def bump(
    session: Session,
    ledger: Ledger,
    kind: str,
    *,
    actor: uuid.UUID | None = None,
    subject: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> int:
    """Append one event; the caller holds the ledger row lock (11.6)."""
    ledger.seq += 1
    ledger.updated_at = utcnow()
    session.add(
        LedgerEvent(
            ledger_id=ledger.id,
            seq=ledger.seq,
            kind=kind,
            actor_participant_id=actor,
            subject_id=subject,
            payload=payload or {},
        )
    )
    return ledger.seq
