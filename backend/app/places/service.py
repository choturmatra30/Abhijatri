"""Reads of published places and listings (#266). Only published rows of a published destination ever leave here."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from math import asin, cos, radians, sin, sqrt
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.destination_services import (
    DestinationNotFound,
    _float,
    _published_destination,
    today_in_display_tz,
)
from app.places.models import DestinationPlace, PlaceInfoReport, PlaceListing
from app.places.reviews import review_counts
from app.places.schemas import (
    Listing,
    ListingPrice,
    PackListing,
    PackPlace,
    PlaceCard,
    PlaceDetail,
    PlaceList,
    PlacePhoto,
    VisitInfo,
)
from app.provenance import Provenance


class PlaceNotFound(DestinationNotFound):
    pass


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance; the screens call it "about", because roads are longer."""
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


def refresh_due(verified_on: date, next_review_on: date | None = None) -> date:
    """The last day a fact counts as recently verified: its own next review, or the shared refresh interval."""
    return next_review_on or verified_on + timedelta(days=get_settings().place_refresh_days)


def _place_base(row: DestinationPlace) -> dict[str, Any]:
    visit = None
    if row.visit_info_verified_on is not None and row.visit_info_source_ref is not None:
        visit = VisitInfo(
            fee_min_bdt=row.fee_min_bdt,
            fee_max_bdt=row.fee_max_bdt,
            fee_note_bn=row.fee_note_bn,
            fee_note_en=row.fee_note_en,
            hours_bn=row.hours_bn,
            hours_en=row.hours_en,
            verified_on=row.visit_info_verified_on,
            refresh_due_on=refresh_due(row.visit_info_verified_on),
            source_ref=row.visit_info_source_ref,
            is_estimate=row.visit_info_is_estimate,
        )
    photo = None
    if row.photo_src and row.photo_credit and row.photo_licence and row.photo_source_url and row.photo_alt_bn and row.photo_alt_en:
        photo = PlacePhoto(
            src=row.photo_src,
            alt_bn=row.photo_alt_bn,
            alt_en=row.photo_alt_en,
            credit=row.photo_credit,
            licence=row.photo_licence,
            source_url=row.photo_source_url,
        )
    return {
        "id": row.id,
        "destination_id": row.destination_id,
        "slug": row.slug,
        "place_type": row.place_type,
        "name_bn": row.name_bn,
        "name_en": row.name_en,
        "summary_bn": row.summary_bn,
        "summary_en": row.summary_en,
        "latitude": float(row.latitude),
        "longitude": float(row.longitude),
        "visit_info": visit,
        "photo": photo,
        "is_estimate": row.is_estimate,
        "refresh_due_on": refresh_due(row.verified_on, row.next_review_on),
        "provenance": Provenance.model_validate(row),
    }


def _listing_base(row: PlaceListing) -> dict[str, Any]:
    price = None
    if row.price_min_bdt is not None and row.price_max_bdt is not None and row.price_verified_on is not None:
        price = ListingPrice(
            min_bdt=row.price_min_bdt,
            max_bdt=row.price_max_bdt,
            unit=row.price_unit,
            verified_on=row.price_verified_on,
            refresh_due_on=refresh_due(row.price_verified_on),
            source_ref=row.price_source_ref,
            is_estimate=row.price_is_estimate,
        )
    return {
        "id": row.id,
        "place_id": row.place_id,
        "kind": row.kind,
        "name_bn": row.name_bn,
        "name_en": row.name_en,
        "summary_bn": row.summary_bn,
        "summary_en": row.summary_en,
        "price_band": row.price_band,
        "price": price,
        "facilities": list(row.facilities or []),
        "phone": row.phone,
        "website": row.website,
        "address_bn": row.address_bn,
        "address_en": row.address_en,
        "latitude": _float(row.latitude),
        "longitude": _float(row.longitude),
        "distance_km": _float(row.distance_km),
        "is_estimate": row.is_estimate,
        "refresh_due_on": refresh_due(row.verified_on, row.next_review_on),
        "provenance": Provenance.model_validate(row),
    }


def _place_rows(session: Session, destination_id: uuid.UUID) -> Sequence[DestinationPlace]:
    return session.scalars(
        select(DestinationPlace)
        .where(DestinationPlace.destination_id == destination_id, DestinationPlace.is_published.is_(True))
        .order_by(DestinationPlace.sort_order, DestinationPlace.name_en, DestinationPlace.id)
    ).all()


def _listing_rows(session: Session, place_ids: Iterable[uuid.UUID]) -> Sequence[PlaceListing]:
    return session.scalars(
        select(PlaceListing)
        .where(PlaceListing.place_id.in_(list(place_ids)), PlaceListing.is_published.is_(True))
        .order_by(PlaceListing.kind, PlaceListing.sort_order, PlaceListing.name_en, PlaceListing.id)
    ).all()


def _being_checked(session: Session, column: Any, ids: list[uuid.UUID]) -> set[uuid.UUID]:
    if not ids:
        return set()
    return set(session.scalars(select(column).where(column.in_(ids), PlaceInfoReport.state == "being_checked").distinct()))


def _cards(session: Session, rows: Sequence[DestinationPlace]) -> list[dict[str, Any]]:
    ids = [row.id for row in rows]
    counts: dict[tuple[uuid.UUID, str], int] = {}
    if ids:
        for place_id, kind, count in session.execute(
            select(PlaceListing.place_id, PlaceListing.kind, func.count())
            .where(PlaceListing.place_id.in_(ids), PlaceListing.is_published.is_(True))
            .group_by(PlaceListing.place_id, PlaceListing.kind)
        ):
            counts[(place_id, kind)] = count
    checking = _being_checked(session, PlaceInfoReport.place_id, ids)
    reviewed = review_counts(session, ids)
    return [
        _place_base(row)
        | {f"{kind}_count": counts.get((row.id, kind), 0) for kind in ("stay", "eat", "do")}
        | {"review_count": reviewed.get(row.id, 0), "being_checked": row.id in checking}
        for row in rows
    ]


def list_places(session: Session, destination_id: uuid.UUID, *, today: date | None = None) -> PlaceList:
    _published_destination(session, destination_id)
    rows = _place_rows(session, destination_id)
    return PlaceList(
        destination_id=destination_id,
        as_of=today or today_in_display_tz(),
        items=[PlaceCard(**card) for card in _cards(session, rows)],
    )


def published_place(session: Session, destination_id: uuid.UUID, reference: str) -> DestinationPlace:
    """A place by its slug (the page address) or its id."""
    query = select(DestinationPlace).where(
        DestinationPlace.destination_id == destination_id, DestinationPlace.is_published.is_(True)
    )
    try:
        query = query.where(DestinationPlace.id == uuid.UUID(reference))
    except ValueError:
        query = query.where(DestinationPlace.slug == reference)
    row = session.scalar(query)
    if row is None:
        raise PlaceNotFound("place not found")
    return row


def place_detail(session: Session, destination_id: uuid.UUID, reference: str, *, today: date | None = None) -> PlaceDetail:
    destination = _published_destination(session, destination_id)
    row = published_place(session, destination_id, reference)
    listings = _listing_rows(session, [row.id])
    checking = _being_checked(session, PlaceInfoReport.listing_id, [item.id for item in listings])
    shown: dict[str, list[Listing]] = {"stay": [], "eat": [], "do": []}
    for item in listings:
        shown[item.kind].append(Listing(**_listing_base(item), being_checked=item.id in checking))
    return PlaceDetail(
        **_cards(session, [row])[0],
        destination_name_bn=destination.name_bn,
        destination_name_en=destination.name_en,
        as_of=today or today_in_display_tz(),
        stays=shown["stay"],
        eats=shown["eat"],
        activities=shown["do"],
    )


def pack_places(session: Session, destination_id: uuid.UUID) -> list[PackPlace]:
    """Every published place with its listings, for the offline pack. Staff checks are live state and stay out."""
    rows = _place_rows(session, destination_id)
    by_place: dict[uuid.UUID, list[PackListing]] = {row.id: [] for row in rows}
    for item in _listing_rows(session, by_place):
        by_place[item.place_id].append(PackListing(**_listing_base(item)))
    return [PackPlace(**_place_base(row), listings=by_place[row.id]) for row in rows]
