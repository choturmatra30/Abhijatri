""""Report wrong info" on a place or a listing (#266 scope 8, R11).

The same shape as review reports: members with their account, visitors with a challenge and a keyed network digest,
both limited by the shared report allowances. A report only queues a task. No path here writes to a place or a
listing: staff correct the content at its source, and "being checked" is the state of the report.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin import audit, tasks
from app.admin.actions import require_reason
from app.admin.cases import ensure_not_restricted
from app.auth.sessions import Principal
from app.errors import ApiError
from app.models import Destination, DestinationStatus, ModerationTask
from app.places.models import DestinationPlace, PlaceInfoReport, PlaceListing

TASK_TYPE = "place_report"
LABELS: dict[str, tuple[str, str]] = {
    "closed": ("বন্ধ হয়ে গেছে", "Closed"),
    "wrong_price": ("দাম ভুল", "Wrong price"),
    "wrong_contact": ("যোগাযোগের তথ্য ভুল", "Wrong contact"),
    "wrong_location": ("অবস্থান ভুল", "Wrong location"),
    "other": ("অন্যান্য", "Other"),
}
TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"being_checked", "resolved", "dismissed"}),
    "being_checked": frozenset({"resolved", "dismissed"}),
}


def _exists(session: Session, target_type: str, target_id: uuid.UUID) -> bool:
    """Published, in a published destination; anything else is not disclosed."""
    query = select(DestinationPlace.id).join(Destination, Destination.id == DestinationPlace.destination_id).where(
        DestinationPlace.is_published.is_(True), Destination.status == DestinationStatus.PUBLISHED
    )
    if target_type == "place":
        query = query.where(DestinationPlace.id == target_id)
    else:
        query = query.join(PlaceListing, PlaceListing.place_id == DestinationPlace.id).where(
            PlaceListing.id == target_id, PlaceListing.is_published.is_(True)
        )
    return session.scalar(query) is not None


def _save(session: Session, report: PlaceInfoReport) -> bool:
    try:
        with session.begin_nested():
            session.add(report)
            session.flush()
    except IntegrityError:
        return False  # the same person already has a report open on this record
    tasks.ensure_task(session, TASK_TYPE, report.id, priority=1)
    return True


def _target(target_type: str, target_id: uuid.UUID) -> dict[str, uuid.UUID]:
    return {"place_id": target_id} if target_type == "place" else {"listing_id": target_id}


def _note(value: str | None) -> str | None:
    return (value or "").strip() or None


def create_member_report(
    session: Session, reporter: Principal, *, target_type: str, target_id: uuid.UUID, reason: str, note: str | None
) -> PlaceInfoReport:
    ensure_not_restricted(session, reporter.user.id)
    if not _exists(session, target_type, target_id):
        raise ApiError("NOT_FOUND")
    report = PlaceInfoReport(
        **_target(target_type, target_id), reporter_user_id=reporter.user.id, reason_code=reason, note=_note(note)
    )
    if not _save(session, report):
        raise ApiError("DUPLICATE_OPEN_REPORT")
    audit.record(
        session, actor=reporter, action="place_report.create", target_type="place_report", target_id=report.id, reason=reason,
        metadata={target_type: str(target_id)},
    )
    return report


def create_anonymous_report(
    session: Session, *, target_type: str, target_id: uuid.UUID, reason: str, note: str | None, scope: bytes
) -> bool:
    """The caller answers the same whether or not a row was made."""
    if not _exists(session, target_type, target_id):
        return False
    report = PlaceInfoReport(**_target(target_type, target_id), reporter_scope_hash=scope, reason_code=reason, note=_note(note))
    if not _save(session, report):
        return False
    audit.record(
        session, actor=None, action="place_report.create_anonymous", target_type="place_report", target_id=report.id, reason=reason,
        metadata={target_type: str(target_id)},
    )
    return True


# ---- staff ----


def transition(
    session: Session,
    principal: Principal,
    *,
    report_id: uuid.UUID,
    to: str,
    expected_version: int,
    reason_code: str,
    note: str | None,
    task_id: uuid.UUID,
    lease_token: uuid.UUID,
    request_id: str | None,
) -> dict[str, Any]:
    require_reason("place_report", reason_code)
    report = session.scalar(select(PlaceInfoReport).where(PlaceInfoReport.id == report_id).with_for_update())
    if report is None:
        raise ApiError("NOT_FOUND")
    task = tasks.require_lease(session, principal, task_id, lease_token, report_id)
    if report.version != expected_version:
        raise ApiError("REVIEW_VERSION_CONFLICT")
    if to not in TRANSITIONS.get(report.state, frozenset()):
        raise ApiError("TRANSITION_NOT_ALLOWED")
    previous, report.state, report.version = report.state, to, report.version + 1
    if to in ("resolved", "dismissed"):
        report.resolved_by, report.resolved_at, report.resolution_note = principal.user.id, datetime.now(UTC), _note(note)
        tasks.complete(task)
    audit.record(
        session, actor=principal, action=f"place_report.{to}", target_type="place_report", target_id=report.id, reason=reason_code,
        metadata={"from": previous, "to": to, "place_id": str(report.place_id) if report.place_id else None,
                  "listing_id": str(report.listing_id) if report.listing_id else None},
        request_id=request_id,
    )
    return {"report_id": str(report.id), "state": report.state, "version": report.version}


def task_summary(session: Session, task: ModerationTask) -> dict[str, Any] | None:
    report = session.get(PlaceInfoReport, task.subject_id)
    if report is None:
        return None
    listing = session.get(PlaceListing, report.listing_id) if report.listing_id else None
    place = session.get(DestinationPlace, listing.place_id if listing else report.place_id)
    if place is None:
        return None
    destination = session.get(Destination, place.destination_id)
    record = listing or place
    return {
        "kind": "place_report",
        "report_id": str(report.id),
        "state": report.state,
        "version": report.version,
        "reason_code": report.reason_code,
        "reason_label": {"bn": LABELS[report.reason_code][0], "en": LABELS[report.reason_code][1]},
        "source": "member" if report.reporter_user_id else "anonymous",
        "note": report.note,
        "target_type": "listing" if listing else "place",
        "target_id": str(record.id),
        "target_name_bn": record.name_bn,
        "target_name_en": record.name_en,
        "listing_kind": listing.kind if listing else None,
        "place": {"id": str(place.id), "slug": place.slug, "name_bn": place.name_bn, "name_en": place.name_en},
        "destination": {"id": str(destination.id), "name_bn": destination.name_bn, "name_en": destination.name_en} if destination else None,
        # What the public page says now, so the report can be compared with it.
        "current": {
            "phone": listing.phone if listing else None,
            "website": listing.website if listing else None,
            "price_min_bdt": listing.price_min_bdt if listing else place.fee_min_bdt,
            "price_max_bdt": listing.price_max_bdt if listing else place.fee_max_bdt,
            "price_unit": listing.price_unit if listing else None,
            "latitude": float(record.latitude) if record.latitude is not None else None,
            "longitude": float(record.longitude) if record.longitude is not None else None,
            "source_ref": record.source_ref,
            "verified_on": record.verified_on.isoformat(),
        },
        "created_at": report.created_at.isoformat(),
    }
