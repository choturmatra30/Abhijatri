"""Cost Splitter tables (Features/Cost-Splitter-System-Design.md section 11).

The ``ledgers`` module owns every table with the ``ledger_`` prefix; no other module reads or writes them
(CS-01). Money is ``BIGINT`` paisa (11.3, AM-4). The database enforces what must never be wrong:

- payers and shares of an expense add up to its amount (deferred constraint triggers, checked at commit);
- expense revisions, settlement events and the ledger event feed are append-only;
- payers, shares and settlements point at **participants** with ``ON DELETE RESTRICT``; a deleted account
  only clears ``user_id`` and turns the label into "Former participant" (B6, CS-A7).

Registered from ``app/models.py``. Migration ``0026_ledgers`` creates the same tables with row-level security
and no browser-role grants, and moves the tour budget of migration ``0024`` into them (11.9).
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    DDL,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

CATEGORIES = ("intercity_transport", "accommodation", "food", "local_transport", "entry_fee", "guide_permit", "activity", "other")
LEGACY_CATEGORIES = ("TRANSPORT", "STAY", "FOOD", "ENTRY", "OTHER")  # migrated tour rows (16.4)
SPLIT_METHODS = ("EQUAL", "EXACT", "PERCENT", "SHARES")
SETTLEMENT_STATES = ("PENDING", "CONFIRMED", "REJECTED", "VOIDED")
CORRECTION_STATES = ("PENDING", "APPROVED", "REJECTED", "WITHDRAWN", "EXPIRED", "SUPERSEDED")
METHOD_LABELS = ("BKASH", "NAGAD", "ROCKET", "CASH", "BANK", "OTHER")
FORMER_LABEL = "Former participant"


def utcnow() -> datetime:
    return datetime.now(UTC)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _stamps() -> tuple[Any, Any]:
    return (
        mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()")),
        mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"), onupdate=utcnow),
    )


class Ledger(Base):
    """A shared expense group for one trip ("TripExpenseGroup"), standalone or linked to a tour."""

    __tablename__ = "ledgers"
    __table_args__ = (
        CheckConstraint("kind IN ('STANDALONE', 'TOUR')", name="ck_ledgers_kind"),
        CheckConstraint("(kind = 'TOUR') = (tour_id IS NOT NULL)", name="ck_ledgers_tour"),
        CheckConstraint("char_length(title) BETWEEN 2 AND 80", name="ck_ledgers_title"),
        CheckConstraint("(start_date IS NULL) = (end_date IS NULL)", name="ck_ledgers_dates_pair"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_ledgers_dates_order"),
        CheckConstraint("currency = 'BDT'", name="ck_ledgers_currency"),
        CheckConstraint("state IN ('OPEN', 'CLOSED', 'ARCHIVED')", name="ck_ledgers_state"),
        CheckConstraint(
            "budget_basis IS NULL OR budget_basis IN ('PER_PERSON_PER_DAY', 'PER_PERSON_PER_TRIP', 'GROUP_PER_TRIP')",
            name="ck_ledgers_budget_basis",
        ),
        CheckConstraint("budget_basis IS NULL OR budget_min_paisa IS NOT NULL", name="ck_ledgers_budget_needs_range"),
        CheckConstraint(
            "budget_min_paisa IS NULL OR (budget_min_paisa > 0 AND budget_max_paisa >= budget_min_paisa)",
            name="ck_ledgers_budget_range",
        ),
        CheckConstraint("budget_party_size IS NULL OR budget_party_size BETWEEN 1 AND 30", name="ck_ledgers_budget_party"),
        CheckConstraint("plan_source IS NULL OR plan_source IN ('MANUAL', 'TOUR_RANGE', 'TRIP_BRIEF')", name="ck_ledgers_plan_source"),
        CheckConstraint("feedback_outcome IS NULL OR feedback_outcome IN ('SHARED', 'DECLINED')", name="ck_ledgers_feedback_outcome"),
        CheckConstraint("seq >= 0 AND version >= 1", name="ck_ledgers_counters"),
        Index("uq_ledgers_tour", "tour_id", unique=True, postgresql_where=text("tour_id IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    tour_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tours.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="BDT", server_default="BDT")
    state: Mapped[str] = mapped_column(String(8), nullable=False, default="OPEN", server_default="OPEN")
    owner_participant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    budget_basis: Mapped[str | None] = mapped_column(String(20))
    budget_min_paisa: Mapped[int | None] = mapped_column(BigInteger)
    budget_max_paisa: Mapped[int | None] = mapped_column(BigInteger)
    budget_party_size: Mapped[int | None] = mapped_column(SmallInteger)
    plan_source: Mapped[str | None] = mapped_column(String(10))
    plan_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    plan_brief_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    plan_rules_version: Mapped[str | None] = mapped_column(String(40))
    plan_catalogue_version: Mapped[str | None] = mapped_column(String(64))
    plan_linked_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    plan_linked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    feedback_offered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 16.6, Phase 5
    # #267: the answer to "share the costs?", given once; the choices wait here only while the offer is open.
    feedback_outcome: Mapped[str | None] = mapped_column(String(8))
    feedback_destination_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    feedback_place_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerParticipant(Base):
    """A member, a placeholder (name only, claimable) or a companion counted in a guardian's balance."""

    __tablename__ = "ledger_participants"
    __table_args__ = (
        CheckConstraint("kind IN ('MEMBER', 'PLACEHOLDER', 'COMPANION')", name="ck_ledger_participants_kind"),
        CheckConstraint("role IS NULL OR role IN ('OWNER', 'ORGANISER', 'PARTICIPANT')", name="ck_ledger_participants_role"),
        CheckConstraint("(kind = 'COMPANION') = (responsible_participant_id IS NOT NULL)", name="ck_ledger_participants_companion"),
        CheckConstraint("kind <> 'MEMBER' OR role IS NOT NULL", name="ck_ledger_participants_member_role"),
        CheckConstraint("kind = 'MEMBER' OR user_id IS NULL", name="ck_ledger_participants_user"),
        CheckConstraint("default_weight BETWEEN 1 AND 99", name="ck_ledger_participants_weight"),
        CheckConstraint("char_length(label) BETWEEN 1 AND 60", name="ck_ledger_participants_label"),
        UniqueConstraint("ledger_id", "position", name="uq_ledger_participants_position"),
        Index("uq_ledger_participants_user", "ledger_id", "user_id", unique=True, postgresql_where=text("user_id IS NOT NULL")),
        Index("uq_ledger_participants_owner", "ledger_id", unique=True, postgresql_where=text("role = 'OWNER' AND left_at IS NULL")),
        Index("ix_ledger_participants_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    role: Mapped[str | None] = mapped_column(String(12))
    responsible_participant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"))
    label: Mapped[str] = mapped_column(String(60), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    default_weight: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    include_in_new: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claimed_from_placeholder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    external_ref: Mapped[str | None] = mapped_column(String(64))
    feedback_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 16.6, Phase 5
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerInvitation(Base):
    """A link or personal invitation to a standalone ledger; only the SHA-256 of the token is stored (14.7)."""

    __tablename__ = "ledger_invitations"
    __table_args__ = (
        CheckConstraint("kind IN ('LINK', 'PERSONAL')", name="ck_ledger_invitations_kind"),
        CheckConstraint("max_uses BETWEEN 1 AND 30 AND uses >= 0 AND uses <= max_uses", name="ck_ledger_invitations_uses"),
        CheckConstraint("kind = 'LINK' OR max_uses = 1", name="ck_ledger_invitations_personal_once"),
        Index("uq_ledger_invitations_token", "token_hash", unique=True),
        Index("ix_ledger_invitations_ledger", "ledger_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    placeholder_participant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ledger_participants.id", ondelete="CASCADE"))
    invitee_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    max_uses: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=30, server_default="30")
    uses: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ledger_participants.id", ondelete="SET NULL"))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerExpense(Base):
    """One recorded spending ("Expense"). Soft-deleted and restorable; every change is a revision."""

    __tablename__ = "ledger_expenses"
    __table_args__ = (
        CheckConstraint("amount_paisa > 0 AND amount_paisa <= 100000000", name="ck_ledger_expenses_amount"),
        CheckConstraint("char_length(description) BETWEEN 2 AND 200", name="ck_ledger_expenses_description"),
        CheckConstraint(_in("category", CATEGORIES + LEGACY_CATEGORIES), name="ck_ledger_expenses_category"),
        CheckConstraint(_in("split_method", SPLIT_METHODS), name="ck_ledger_expenses_split_method"),
        CheckConstraint("note IS NULL OR char_length(note) <= 500", name="ck_ledger_expenses_note"),
        CheckConstraint("flag_state IS NULL OR flag_state IN ('OPEN', 'RESOLVED')", name="ck_ledger_expenses_flag"),
        CheckConstraint("version >= 1", name="ck_ledger_expenses_version"),
        CheckConstraint(
            "(original_amount_minor IS NULL) = (original_currency IS NULL) AND (original_currency IS NULL) = (original_exponent IS NULL)"
            " AND (original_currency IS NULL) = (fx_rate IS NULL) AND (original_currency IS NULL) = (fx_source IS NULL)"
            " AND (original_currency IS NULL) = (fx_at IS NULL)",
            name="ck_ledger_expenses_fx_all_or_none",
        ),
        CheckConstraint("fx_rate IS NULL OR fx_rate > 0", name="ck_ledger_expenses_fx_rate"),
        CheckConstraint("original_currency IS NULL OR original_currency ~ '^[A-Z]{3}$'", name="ck_ledger_expenses_fx_currency"),
        Index("uq_ledger_expenses_client", "ledger_id", "client_id", unique=True, postgresql_where=text("client_id IS NOT NULL")),
        Index("ix_ledger_expenses_ledger", "ledger_id", "deleted_at", "incurred_on"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    author_participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount_paisa: Mapped[int] = mapped_column(BigInteger, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    incurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    split_method: Mapped[str] = mapped_column(String(8), nullable=False)
    rotation: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    note: Mapped[str | None] = mapped_column(String(500))
    original_amount_minor: Mapped[int | None] = mapped_column(BigInteger)
    original_currency: Mapped[str | None] = mapped_column(String(3))
    original_exponent: Mapped[int | None] = mapped_column(SmallInteger)
    fx_rate: Mapped[Any | None] = mapped_column(Numeric(20, 10))
    fx_source: Mapped[str | None] = mapped_column(String(40))
    fx_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    receipt_object: Mapped[str | None] = mapped_column(String(200))
    flag_state: Mapped[str | None] = mapped_column(String(8))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by_participant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerExpensePayer(Base):
    __tablename__ = "ledger_expense_payers"
    __table_args__ = (
        PrimaryKeyConstraint("expense_id", "participant_id", name="ledger_expense_payers_pkey"),
        CheckConstraint("amount_paisa > 0", name="ck_ledger_expense_payers_amount"),
        Index("ix_ledger_expense_payers_participant", "participant_id"),
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_expenses.id", ondelete="CASCADE"), nullable=False)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    amount_paisa: Mapped[int] = mapped_column(BigInteger, nullable=False)


class LedgerExpenseShare(Base):
    """One participant's part of an expense ("ExpenseSplit"). ``input_value`` is the typed percent, weight or BDT."""

    __tablename__ = "ledger_expense_shares"
    __table_args__ = (
        PrimaryKeyConstraint("expense_id", "participant_id", name="ledger_expense_shares_pkey"),
        CheckConstraint("share_paisa >= 0", name="ck_ledger_expense_shares_share"),
        Index("ix_ledger_expense_shares_participant", "participant_id"),
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_expenses.id", ondelete="CASCADE"), nullable=False)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    share_paisa: Mapped[int] = mapped_column(BigInteger, nullable=False)
    input_value: Mapped[Any | None] = mapped_column(Numeric(12, 2))


class LedgerExpenseRevision(Base):
    """Expense history: every version of every expense (append-only, constraint 2)."""

    __tablename__ = "ledger_expense_revisions"
    __table_args__ = (
        CheckConstraint("action IN ('CREATED', 'EDITED', 'DELETED', 'RESTORED', 'CORRECTED')", name="ck_ledger_expense_revisions_action"),
        CheckConstraint("(action = 'CORRECTED') = (correction_id IS NOT NULL)", name="ck_ledger_expense_revisions_correction"),
        UniqueConstraint("expense_id", "version", name="uq_ledger_expense_revisions_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    expense_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_expenses.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    actor_participant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    correction_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    migrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))


class LedgerCorrection(Base):
    """An organiser's justified proposal to change someone else's expense (CS-02, 7.2.1)."""

    __tablename__ = "ledger_corrections"
    __table_args__ = (
        CheckConstraint(_in("state", CORRECTION_STATES), name="ck_ledger_corrections_state"),
        CheckConstraint("approval_rule IN ('AUTHOR', 'FALLBACK')", name="ck_ledger_corrections_rule"),
        CheckConstraint("char_length(justification) BETWEEN 10 AND 500", name="ck_ledger_corrections_justification"),
        Index("ix_ledger_corrections_expense", "expense_id", "state"),
        Index("ix_ledger_corrections_due", "state", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    expense_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_expenses.id", ondelete="CASCADE"), nullable=False)
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_by_participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    justification: Mapped[str] = mapped_column(String(500), nullable=False)
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(10), nullable=False, default="PENDING", server_default="PENDING")
    approval_rule: Mapped[str] = mapped_column(String(8), nullable=False, default="AUTHOR", server_default="AUTHOR")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerCorrectionApproval(Base):
    __tablename__ = "ledger_correction_approvals"
    __table_args__ = (
        PrimaryKeyConstraint("correction_id", "participant_id", name="ledger_correction_approvals_pkey"),
        CheckConstraint("decision IN ('APPROVE', 'REJECT')", name="ck_ledger_correction_approvals_decision"),
    )

    correction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_corrections.id", ondelete="CASCADE"), nullable=False)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    decision: Mapped[str] = mapped_column(String(8), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))


class LedgerSettlement(Base):
    """A payment made outside Abhijatri and recorded here; it counts only once the receiver confirms (CS-03)."""

    __tablename__ = "ledger_settlements"
    __table_args__ = (
        CheckConstraint("from_participant_id <> to_participant_id", name="ck_ledger_settlements_parties"),
        CheckConstraint("amount_paisa > 0", name="ck_ledger_settlements_amount"),
        CheckConstraint(_in("state", SETTLEMENT_STATES), name="ck_ledger_settlements_state"),
        CheckConstraint("state <> 'CONFIRMED' OR confirmed_by_participant_id IS NOT NULL", name="ck_ledger_settlements_confirmer"),
        CheckConstraint("method_label IS NULL OR " + _in("method_label", METHOD_LABELS), name="ck_ledger_settlements_method"),
        CheckConstraint("note IS NULL OR char_length(note) <= 140", name="ck_ledger_settlements_note"),
        CheckConstraint("version >= 1", name="ck_ledger_settlements_version"),
        Index("uq_ledger_settlements_client", "ledger_id", "client_id", unique=True, postgresql_where=text("client_id IS NOT NULL")),
        Index("ix_ledger_settlements_ledger_state", "ledger_id", "state"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    from_participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    to_participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    amount_paisa: Mapped[int] = mapped_column(BigInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(10), nullable=False, default="PENDING", server_default="PENDING")
    recorded_by_participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"), nullable=False)
    confirmed_by_participant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ledger_participants.id", ondelete="RESTRICT"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_requested_by_participant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # CONFIRMED -> VOIDED needs both sides
    method_label: Mapped[str | None] = mapped_column(String(8))
    note: Mapped[str | None] = mapped_column(String(140))
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    created_at, updated_at = _stamps()


class LedgerSettlementEvent(Base):
    """Settlement history, kept apart from expense history (constraint 2). Append-only."""

    __tablename__ = "ledger_settlement_events"
    __table_args__ = (
        CheckConstraint("action IN ('RECORDED', 'CONFIRMED', 'REJECTED', 'VOIDED', 'VOID_REQUESTED', 'VOID_WITHDRAWN', 'VOID_DECLINED')", name="ck_ledger_settlement_events_action"),
        Index("ix_ledger_settlement_events_settlement", "settlement_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    settlement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_settlements.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String(14), nullable=False)
    actor_participant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reason: Mapped[str | None] = mapped_column(String(500))
    migrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))


class LedgerEvent(Base):
    """Append-only change feed and audit trail of a ledger ("ExpenseAuditLog"), numbered by ``seq``."""

    __tablename__ = "ledger_events"
    __table_args__ = (
        UniqueConstraint("ledger_id", "seq", name="uq_ledger_events_seq"),
        CheckConstraint("seq >= 1", name="ck_ledger_events_seq"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    ledger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledgers.id", ondelete="CASCADE"), nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_participant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))


class LedgerFeedbackCandidate(Base):
    """16.6 and #267: an anonymised category summary offered to staff, from a ledger whose members all agreed or
    from one member's quick cost form. It never points at the travellers: ``trip_key`` is a keyed one-way digest."""

    __tablename__ = "ledger_feedback_candidates"
    __table_args__ = (
        CheckConstraint("party_size BETWEEN 1 AND 30", name="ck_ledger_feedback_party"),
        CheckConstraint("days IS NULL OR days BETWEEN 1 AND 60", name="ck_ledger_feedback_days"),
        CheckConstraint("status IN ('NEW', 'USED', 'DISMISSED')", name="ck_ledger_feedback_status"),
        CheckConstraint("origin IN ('LEDGER', 'QUICK_FORM')", name="ck_ledger_feedback_origin"),
        CheckConstraint("(origin = 'QUICK_FORM') = (trip_key IS NOT NULL)", name="ck_ledger_feedback_trip_key"),
        CheckConstraint("NOT (sealed AND status = 'USED')", name="ck_ledger_feedback_sealed_unused"),
        CheckConstraint("status <> 'DISMISSED' OR decision_reason IS NOT NULL", name="ck_ledger_feedback_dismiss_reason"),
        Index("uq_ledger_feedback_trip_key", "trip_key", unique=True, postgresql_where=text("trip_key IS NOT NULL")),
        Index("ix_ledger_feedback_status_created", "status", text("created_at DESC"), text("id DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    destination_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("destinations.id", ondelete="SET NULL"))
    start_date: Mapped[date | None] = mapped_column(Date)
    days: Mapped[int | None] = mapped_column(SmallInteger)
    party_size: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    category_totals_bdt: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="NEW", server_default="NEW")
    origin: Mapped[str] = mapped_column(String(10), nullable=False, default="LEDGER", server_default="LEDGER")
    trip_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    category_detail_bdt: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    visited_place_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    plan_comparison: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    sealed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL", name="fk_ledger_feedback_decided_by"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    price_record_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("now()"))


# ---------------------------------------------------------------- database rules (11.8)

AMOUNTS_ADD_UP = """
CREATE OR REPLACE FUNCTION ledger_expense_amounts_add_up() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
DECLARE target uuid; amount bigint; paid bigint; shared bigint;
BEGIN
  IF TG_TABLE_NAME = 'ledger_expenses' THEN target := NEW.id;
  ELSE target := COALESCE(NEW.expense_id, OLD.expense_id);
  END IF;
  SELECT e.amount_paisa INTO amount FROM ledger_expenses e WHERE e.id = target;
  IF amount IS NULL THEN RETURN NULL; END IF;
  SELECT COALESCE(SUM(p.amount_paisa), 0) INTO paid FROM ledger_expense_payers p WHERE p.expense_id = target;
  SELECT COALESCE(SUM(s.share_paisa), 0) INTO shared FROM ledger_expense_shares s WHERE s.expense_id = target;
  IF paid <> amount THEN
    RAISE EXCEPTION 'expense payers (%) must add up to the amount (%)', paid, amount USING ERRCODE = 'check_violation';
  END IF;
  IF shared <> amount THEN
    RAISE EXCEPTION 'expense shares (%) must add up to the amount (%)', shared, amount USING ERRCODE = 'check_violation';
  END IF;
  RETURN NULL;
END $$;
"""
AMOUNTS_TRIGGERS = {
    "ledger_expenses": """CREATE CONSTRAINT TRIGGER ledger_expenses_add_up AFTER INSERT OR UPDATE OF amount_paisa ON ledger_expenses
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ledger_expense_amounts_add_up();""",
    "ledger_expense_payers": """CREATE CONSTRAINT TRIGGER ledger_expense_payers_add_up AFTER INSERT OR UPDATE OR DELETE ON ledger_expense_payers
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ledger_expense_amounts_add_up();""",
    "ledger_expense_shares": """CREATE CONSTRAINT TRIGGER ledger_expense_shares_add_up AFTER INSERT OR UPDATE OR DELETE ON ledger_expense_shares
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ledger_expense_amounts_add_up();""",
}

# Rows of these tables are never changed or removed. The retention purge of a whole ledger (U-6) sets
# ``abhijatri.ledger_purge = on`` for its transaction so the cascade from ``ledgers`` can delete them.
APPEND_ONLY = """
CREATE OR REPLACE FUNCTION ledger_rows_are_append_only() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_setting('abhijatri.ledger_purge', true) = 'on' THEN RETURN OLD; END IF;
  RAISE EXCEPTION '% rows are append-only', TG_TABLE_NAME USING ERRCODE = 'check_violation';
END $$;
"""
APPEND_ONLY_TABLES = ("ledger_expense_revisions", "ledger_settlement_events", "ledger_events")


def append_only_trigger(table: str) -> str:
    return (
        f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION ledger_rows_are_append_only();"
    )


# Account deletion (CS-A7, B6): ``users`` ON DELETE SET NULL updates the participant row; this keeps every
# amount and replaces the name with the neutral label.
FORMER_PARTICIPANT = f"""
CREATE OR REPLACE FUNCTION ledger_participant_account_gone() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
  IF OLD.user_id IS NOT NULL AND NEW.user_id IS NULL AND NEW.kind = 'MEMBER' THEN
    NEW.label := '{FORMER_LABEL}';
    NEW.include_in_new := false;
    NEW.left_at := COALESCE(NEW.left_at, now());
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER ledger_participants_account_gone BEFORE UPDATE OF user_id ON ledger_participants
  FOR EACH ROW EXECUTE FUNCTION ledger_participant_account_gone();
"""


def _ddl(sql: str) -> DDL:
    return DDL(sql.replace("%", "%%"))  # type: ignore[no-untyped-call]


# Functions first, with the first ledger table; every other table then only adds its trigger, whatever
# order ``create_all`` uses.
event.listen(Ledger.__table__, "after_create", _ddl(AMOUNTS_ADD_UP + APPEND_ONLY))
event.listen(LedgerExpense.__table__, "after_create", _ddl(AMOUNTS_TRIGGERS["ledger_expenses"]))
event.listen(LedgerExpensePayer.__table__, "after_create", _ddl(AMOUNTS_TRIGGERS["ledger_expense_payers"]))
event.listen(LedgerExpenseShare.__table__, "after_create", _ddl(AMOUNTS_TRIGGERS["ledger_expense_shares"]))
event.listen(LedgerExpenseRevision.__table__, "after_create", _ddl(append_only_trigger("ledger_expense_revisions")))
event.listen(LedgerSettlementEvent.__table__, "after_create", _ddl(append_only_trigger("ledger_settlement_events")))
event.listen(LedgerEvent.__table__, "after_create", _ddl(append_only_trigger("ledger_events")))
event.listen(LedgerParticipant.__table__, "after_create", _ddl(FORMER_PARTICIPANT))
