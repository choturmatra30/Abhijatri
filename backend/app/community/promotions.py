"""Field reports offered as candidates for an advisory or a price (Community-Backend 5.5, 7.10).

A promotion never creates or changes an advisory or a price (AC 8). Staff verify the report outside the Community,
create the record with the existing tools and then name that record when they accept the promotion.
"""

import uuid
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin import audit
from app.community import policy
from app.community import schemas as S
from app.community.models import Community, CommunityPost, CommunityPromotion
from app.community.policy import Actor, invalid
from app.errors import ApiError
from app.models import DestinationAdvisory
from app.planner.models import PlannerPriceRecord
from app.tours.policy import now

# The table an accepted promotion must point to, per target.
RESULT_TABLES: dict[str, tuple[str, Any]] = {
    "ADVISORY_CANDIDATE": ("destination_advisories", DestinationAdvisory),
    "PRICE_CANDIDATE": ("planner_price_records", PlannerPriceRecord),
}


def _view(row: CommunityPromotion) -> dict[str, Any]:
    return {
        "id": str(row.id), "post_id": str(row.post_id), "target": row.target, "status": row.status, "result_ref": row.result_ref, "note": row.note,
        "created_at": S.iso(row.created_at), "decided_at": S.iso(row.decided_at),
    }


def create(session: Session, actor: Actor, post_id: uuid.UUID, body: S.PromotionCreate, request_id: str | None) -> dict[str, Any]:
    community_id = session.scalar(select(CommunityPost.community_id).where(CommunityPost.id == post_id))
    if community_id is None:
        raise ApiError("NOT_FOUND")
    policy.lock_community(session, community_id, "share")
    post = session.scalar(select(CommunityPost).where(CommunityPost.id == post_id).with_for_update(read=True).execution_options(populate_existing=True))
    if post is None:
        raise ApiError("NOT_FOUND")
    if post.kind != "FIELD_REPORT" or post.status != "PUBLISHED":
        raise ApiError("INVALID_TRANSITION")
    if body.target == "PRICE_CANDIDATE" and post.report_subject != "PRICE":
        raise invalid("target")
    row = CommunityPromotion(post_id=post.id, promoted_by=actor.user_id, target=body.target, status="OPEN", note=S.optional_text(body.note, "note", 500), created_at=now())
    session.add(row)
    try:
        session.flush()
    except IntegrityError as error:
        if "uq_community_promotions_open" in str(error.orig):
            raise ApiError("INVALID_TRANSITION") from None  # already waiting for a decision
        raise
    audit.record(
        session, actor=actor.principal, action="community.promotion_created", target_type="community_post", target_id=post.id, request_id=request_id,
        metadata={"promotion_id": str(row.id), "target": row.target},
    )
    return _view(row)


def _check_result(session: Session, target: str, reference: str | None) -> str:
    """``<table>:<id>`` of a record that exists, in the table this kind of candidate leads to."""
    table, model = RESULT_TABLES[target]
    cleaned = S.required_text(reference, "result_ref", 3, 120)
    name, _, identifier = cleaned.partition(":")
    try:
        record_id = uuid.UUID(identifier)
    except ValueError:
        raise invalid("result_ref") from None
    if name != table or session.get(model, record_id) is None:
        raise invalid("result_ref")
    return f"{table}:{record_id}"


def decide(session: Session, actor: Actor, promotion_id: uuid.UUID, body: S.PromotionDecisionIn, request_id: str | None) -> dict[str, Any]:
    row = session.scalar(select(CommunityPromotion).where(CommunityPromotion.id == promotion_id).with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise ApiError("NOT_FOUND")
    if row.status != "OPEN":
        raise ApiError("INVALID_TRANSITION")
    if body.decision == "ACCEPTED":
        row.result_ref = _check_result(session, row.target, body.result_ref)
    elif body.result_ref is not None:
        raise invalid("result_ref")
    row.status, row.decided_by, row.decided_at = body.decision, actor.user_id, now()
    row.note = S.optional_text(body.note, "note", 500) or row.note
    session.flush()
    audit.record(
        session, actor=actor.principal, action="community.promotion_decided", target_type="community_post", target_id=row.post_id, request_id=request_id,
        metadata={"promotion_id": str(row.id), "decision": row.status, "result_ref": row.result_ref},
    )
    return _view(row)


def listing(session: Session, *, status: str | None, after: str | None, limit: int) -> dict[str, Any]:
    query = (
        select(CommunityPromotion, CommunityPost, Community)
        .join(CommunityPost, CommunityPost.id == CommunityPromotion.post_id)
        .join(Community, Community.id == CommunityPost.community_id)
    )
    if status is not None:
        query = query.where(CommunityPromotion.status == status)
    position = S.time_cursor(after, "promotions")
    if position is not None:
        query = query.where(tuple_(CommunityPromotion.created_at, CommunityPromotion.id) < position)
    found = session.execute(query.order_by(CommunityPromotion.created_at.desc(), CommunityPromotion.id.desc()).limit(limit + 1)).all()
    page = found[:limit]
    people = S.load_people(session, [row.promoted_by for row, _, _ in page])
    items = [
        _view(row) | {
            "promoted_by": {"user_id": str(row.promoted_by), "display_name": people.name(row.promoted_by)},
            "post": {
                "title": post.title, "body": post.body, "status": post.status, "report_subject": post.report_subject,
                "observed_on": post.observed_on.isoformat() if post.observed_on else None,
            },
            "community": S.community_label(community),
        }
        for row, post, community in page
    ]
    cursor = S.encode_cursor("promotions", page[-1][0].created_at, page[-1][0].id) if len(found) > limit else None
    return {"items": items, "next_cursor": cursor}
