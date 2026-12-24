"""Reviews, photos and ratings of one place (#268).

Everything is read live from published reviews and approved media, so a place needs no counters of its own and
can never show a pending or rejected item. The rating rules are the destination's: Verified Members make the
Community Rating, guests make Guest Feedback, the two are never added together, and a place with fewer than five
eligible member reviews has counts but no score (Review.md 6).
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import and_, func, literal, or_, select, tuple_
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Review, ReviewMedia, ReviewStatus
from app.places.models import DestinationPlace
from app.places.schemas import PlaceRating, PlaceReviewSummary, ReviewPlace
from app.review_parameters import COMMUNITY_MIN_REVIEWS, community_score


def require_review_place(session: Session, destination_id: uuid.UUID, place_id: uuid.UUID | None) -> None:
    """A review may name only a published place of its own destination."""
    if place_id is None:
        return
    found = session.scalar(
        select(DestinationPlace.id).where(
            DestinationPlace.id == place_id,
            DestinationPlace.destination_id == destination_id,
            DestinationPlace.is_published.is_(True),
        )
    )
    if found is None:
        raise ApiError("VALIDATION_FAILED", field_errors=[{"field": "place_id", "code": "INVALID_VALUE"}])


def review_places(session: Session, place_ids: Collection[uuid.UUID | None]) -> dict[uuid.UUID, ReviewPlace]:
    """The name and address of each published place, for the label on a review."""
    ids = {place_id for place_id in place_ids if place_id is not None}
    if not ids:
        return {}
    rows = session.scalars(
        select(DestinationPlace).where(DestinationPlace.id.in_(ids), DestinationPlace.is_published.is_(True))
    )
    return {row.id: ReviewPlace(id=row.id, slug=row.slug, name_bn=row.name_bn, name_en=row.name_en) for row in rows}


def review_counts(session: Session, place_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not place_ids:
        return {}
    rows = session.execute(
        select(Review.place_id, func.count())
        .where(Review.place_id.in_(place_ids), Review.status == ReviewStatus.PUBLISHED, Review.published_at.is_not(None))
        .group_by(Review.place_id)
    )
    return {place_id: count for place_id, count in rows if place_id is not None}


def summary(session: Session, place_id: uuid.UUID) -> PlaceReviewSummary:
    published = (Review.place_id == place_id, Review.status == ReviewStatus.PUBLISHED, Review.published_at.is_not(None))
    guest = Review.is_guest  # a deleted member's review stays a member review
    reviews, guest_sum, guest_count, member_sum, member_count = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Review.counted_rating).filter(guest), 0),
            func.count(Review.counted_rating).filter(guest),
            func.coalesce(func.sum(Review.counted_rating).filter(~guest), 0),
            func.count(Review.counted_rating).filter(~guest),
        ).where(*published)
    ).one()
    members, guests = int(member_sum or 0), int(guest_sum or 0)
    media = session.scalar(
        select(func.count())
        .select_from(ReviewMedia)
        .join(Review, Review.id == ReviewMedia.review_id)
        .where(*published, ReviewMedia.state == "approved")
    )
    enough = member_count >= COMMUNITY_MIN_REVIEWS
    return PlaceReviewSummary(
        place_id=place_id,
        review_count=reviews,
        media_count=media or 0,
        community_rating=PlaceRating(
            average=members / member_count if enough else None,
            score=community_score(members, member_count),
            count=member_count,
        ),
        guest_feedback=PlaceRating(average=guests / guest_count if guest_count else None, score=None, count=guest_count),
        min_reviews_for_score=COMMUNITY_MIN_REVIEWS,
    )


def media_rows(
    session: Session, place_id: uuid.UUID, *, limit: int, after: tuple[datetime, uuid.UUID] | None = None
) -> list[tuple[ReviewMedia, Review]]:
    """Approved media of the place's published reviews, newest review first, each review's in its author's order."""
    statement = (
        select(ReviewMedia, Review)
        .join(Review, Review.id == ReviewMedia.review_id)
        .where(
            Review.place_id == place_id,
            Review.status == ReviewStatus.PUBLISHED,
            Review.published_at.is_not(None),
            ReviewMedia.state == "approved",
            ReviewMedia.processed_key.is_not(None),
        )
        .order_by(Review.published_at.desc(), Review.id.desc(), ReviewMedia.position, ReviewMedia.id)
        .limit(limit)
    )
    if after is not None:
        moment, media_id = after
        last = session.get(ReviewMedia, media_id)
        later = [Review.published_at < moment]
        if last is not None:  # deleted since the last page: go on with the next review
            same = Review.published_at == moment
            later.append(and_(same, Review.id < last.review_id))
            place_in_review = tuple_(ReviewMedia.position, ReviewMedia.id) > tuple_(literal(last.position), literal(last.id))
            later.append(and_(same, Review.id == last.review_id, place_in_review))
        statement = statement.where(or_(*later))
    return [(item, review) for item, review in session.execute(statement).all()]
