"""Destination > Place > Listing (#266), and "Report wrong info" about either.

A place is somewhere a traveller goes (a beach, a waterfall, a shrine). A listing is a stay, a restaurant or an
activity, and always belongs to one place of the same destination: the composite foreign key makes the database
refuse anything else. Both carry the provenance of every maintained record (``ProvenanceMixin``). Facts that go
out of date faster than the text (entry fee, opening hours, prices) have their own source and checked date.

Rows are never filled from Google or a booking site, and a rating is never stored here (#266 R9).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import ProvenanceMixin, utcnow

PLACE_TYPES = ("beach", "nature", "waterfall", "river", "park", "heritage", "religious", "viewpoint", "museum", "town")
LISTING_KINDS = ("stay", "eat", "do")
PRICE_BANDS = ("budget", "mid", "premium")
PRICE_UNITS = ("room_night", "person_meal", "person", "boat_trip", "vehicle_trip", "group")
REPORT_REASONS = ("closed", "wrong_price", "wrong_contact", "wrong_location", "other")
REPORT_STATES = ("open", "being_checked", "resolved", "dismissed")
SLUG = "^[a-z0-9]+(-[a-z0-9]+)*$"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class DestinationPlace(ProvenanceMixin, Base):
    __tablename__ = "destination_places"
    __table_args__ = (
        UniqueConstraint("destination_id", "slug", name="uq_places_destination_slug"),
        UniqueConstraint("id", "destination_id", name="uq_places_id_destination"),  # target of the composite keys
        CheckConstraint(_in("place_type", PLACE_TYPES), name="ck_places_type"),
        CheckConstraint(f"slug ~ '{SLUG}'", name="ck_places_slug"),
        CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="ck_places_coordinates"),
        CheckConstraint(
            "(fee_min_bdt IS NULL) = (fee_max_bdt IS NULL) AND (fee_min_bdt IS NULL OR (fee_min_bdt >= 0 AND fee_max_bdt >= fee_min_bdt))",
            name="ck_places_fee_range",
        ),
        CheckConstraint("(hours_bn IS NULL) = (hours_en IS NULL)", name="ck_places_hours_pair"),
        CheckConstraint("(fee_note_bn IS NULL) = (fee_note_en IS NULL)", name="ck_places_fee_note_pair"),
        # A fee or opening hours without the day they were checked and where they came from is not a fact.
        CheckConstraint(
            "(fee_min_bdt IS NULL AND hours_bn IS NULL AND fee_note_bn IS NULL) OR "
            "(visit_info_verified_on IS NOT NULL AND visit_info_source_ref IS NOT NULL)",
            name="ck_places_visit_info_sourced",
        ),
        # A photo is shown only with its credit, licence and origin (#266 R4).
        CheckConstraint(
            "num_nonnulls(photo_src, photo_credit, photo_licence, photo_source_url, photo_alt_bn, photo_alt_en) IN (0, 6)",
            name="ck_places_photo_credited",
        ),
        Index("ix_places_destination_order", "destination_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)  # the address of the place page; never changed once published
    place_type: Mapped[str] = mapped_column(String(16), nullable=False)
    name_bn: Mapped[str] = mapped_column(String(160), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    summary_bn: Mapped[str] = mapped_column(Text, nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    fee_min_bdt: Mapped[int | None] = mapped_column(Integer)
    fee_max_bdt: Mapped[int | None] = mapped_column(Integer)
    fee_note_bn: Mapped[str | None] = mapped_column(String(300))
    fee_note_en: Mapped[str | None] = mapped_column(String(300))
    hours_bn: Mapped[str | None] = mapped_column(String(200))
    hours_en: Mapped[str | None] = mapped_column(String(200))
    visit_info_verified_on: Mapped[date | None] = mapped_column(Date)
    visit_info_source_ref: Mapped[str | None] = mapped_column(Text)
    visit_info_is_estimate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    photo_src: Mapped[str | None] = mapped_column(String(300))  # a file this site serves, never a link to another site
    photo_credit: Mapped[str | None] = mapped_column(String(200))
    photo_licence: Mapped[str | None] = mapped_column(String(60))
    photo_source_url: Mapped[str | None] = mapped_column(Text)
    photo_alt_bn: Mapped[str | None] = mapped_column(String(250))
    photo_alt_en: Mapped[str | None] = mapped_column(String(250))
    is_estimate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class PlaceListing(ProvenanceMixin, Base):
    __tablename__ = "place_listings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["place_id", "destination_id"],
            ["destination_places.id", "destination_places.destination_id"],
            name="fk_listings_place_same_destination",
            ondelete="CASCADE",
        ),
        CheckConstraint(_in("kind", LISTING_KINDS), name="ck_listings_kind"),
        CheckConstraint(f"price_band IS NULL OR {_in('price_band', PRICE_BANDS)}", name="ck_listings_price_band"),
        CheckConstraint("kind <> 'stay' OR price_band IS NOT NULL", name="ck_listings_stay_has_band"),
        CheckConstraint(
            "num_nonnulls(price_min_bdt, price_max_bdt, price_unit, price_verified_on, price_source_ref) IN (0, 5)",
            name="ck_listings_price_sourced",
        ),
        CheckConstraint("price_min_bdt IS NULL OR (price_min_bdt >= 0 AND price_max_bdt >= price_min_bdt)", name="ck_listings_price_range"),
        CheckConstraint(f"price_unit IS NULL OR {_in('price_unit', PRICE_UNITS)}", name="ck_listings_price_unit"),
        CheckConstraint(r"phone IS NULL OR phone ~ '^\+?[0-9][0-9 -]{2,30}$'", name="ck_listings_phone"),
        CheckConstraint("website IS NULL OR website ~ '^https?://'", name="ck_listings_website"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_listings_coordinates_pair"),
        CheckConstraint(
            "latitude IS NULL OR (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)", name="ck_listings_coordinates"
        ),
        CheckConstraint("distance_km IS NULL OR distance_km >= 0", name="ck_listings_distance"),
        Index("ix_listings_place_kind", "place_id", "kind", "sort_order"),
        Index("ix_listings_destination", "destination_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False)
    place_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    name_bn: Mapped[str] = mapped_column(String(160), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    summary_bn: Mapped[str] = mapped_column(Text, nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    price_band: Mapped[str | None] = mapped_column(String(8))
    price_min_bdt: Mapped[int | None] = mapped_column(Integer)
    price_max_bdt: Mapped[int | None] = mapped_column(Integer)
    price_unit: Mapped[str | None] = mapped_column(String(16))
    price_verified_on: Mapped[date | None] = mapped_column(Date)
    price_source_ref: Mapped[str | None] = mapped_column(Text)
    price_is_estimate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    facilities: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, default=list, server_default=text("'{}'::varchar[]"))
    phone: Mapped[str | None] = mapped_column(String(32))
    website: Mapped[str | None] = mapped_column(String(300))
    address_bn: Mapped[str | None] = mapped_column(String(300))
    address_en: Mapped[str | None] = mapped_column(String(300))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))  # straight line to the place, set by the loader
    is_estimate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class PlaceInfoReport(Base):
    """"Report wrong info" (#266 scope 8). It never changes the record: staff decide, and content is corrected at its source.

    ``being_checked`` is the state staff set while they verify; the public pages show it. No contact is asked for,
    and an anonymous reporter is only a keyed digest of the network address, as in ``reports``.
    """

    __tablename__ = "place_info_reports"
    __table_args__ = (
        CheckConstraint("num_nonnulls(place_id, listing_id) = 1", name="ck_place_reports_one_target"),
        CheckConstraint(_in("reason_code", REPORT_REASONS), name="ck_place_reports_reason"),
        CheckConstraint(_in("state", REPORT_STATES), name="ck_place_reports_state"),
        CheckConstraint("(reporter_user_id IS NULL) <> (reporter_scope_hash IS NULL)", name="ck_place_reports_source"),
        Index("uq_place_reports_open_member", "reporter_user_id", text("coalesce(place_id, listing_id)"), unique=True,
              postgresql_where=text("reporter_user_id IS NOT NULL AND state IN ('open', 'being_checked')")),
        Index("uq_place_reports_open_scope", "reporter_scope_hash", text("coalesce(place_id, listing_id)"), unique=True,
              postgresql_where=text("reporter_scope_hash IS NOT NULL AND state IN ('open', 'being_checked')")),
        Index("ix_place_reports_place", "place_id"),
        Index("ix_place_reports_listing", "listing_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("destination_places.id", ondelete="CASCADE"))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("place_listings.id", ondelete="CASCADE"))
    reporter_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    reporter_scope_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    reason_code: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="open", server_default="open")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
