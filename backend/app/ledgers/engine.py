"""Cost Splitter calculations (Features/Cost-Splitter-System-Design.md section 13 and 16.2).

Pure module: no database, web or network import, and nothing from ``app.tours`` (CST-U04). Every amount is
an integer number of paisa. ``Decimal`` is used only to parse text, for planner strings, for averages shown
to people and for Phase 5 exchange rates. Standalone and tour-linked ledgers use these functions alike
(constraint 5). ``frontend/src/features/ledgers/engine.ts`` is a line-by-line port; both run the vectors in
``backend/tests/ledger_examples.json``.

Tie rules (decision recorded in the design, 13.7.2): the exact minimiser picks the **highest** index on a tie
and the greedy pass breaks equal amounts by the **later** position. These are the rules the verified vectors
CST-S01 and CST-S02 were produced with; the earlier pseudo-code wording ("smallest i", "position asc") gives
other, equally minimal, pairings and does not reproduce those vectors.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_EXPENSE_PAISA = 100_000_000  # ৳10,00,000.00 (CS-B2)
EXACT_LIMIT = 16  # exact minimisation up to this many non-zero balances (13.7.2)
PERCENT_TOTAL_BP = 10_000
MAX_SHARE_WEIGHT = 99

SPLIT_METHODS = ("EQUAL", "EXACT", "PERCENT", "SHARES")
BASES = ("PER_PERSON_PER_DAY", "PER_PERSON_PER_TRIP", "GROUP_PER_TRIP")

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Whole part: plain digits, Western thousands (1,234,567) or lakh grouping (12,34,567). The last comma group
# always has three digits, so "12,34" or "5,50" is refused, never read as whole taka (issue #119).
_NUMBER = re.compile(r"^(?P<int>\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?:\.(?P<frac>\d+))?$")


class LedgerInvariantError(Exception):
    """A financial invariant failed (13.10). Never an ``assert``: it must survive ``python -O`` (B9)."""


@dataclass(frozen=True)
class InputError(Exception):
    """A value the person typed cannot be used. ``field`` and ``code`` go into ``field_errors``."""

    field: str
    code: str

    def __str__(self) -> str:
        return f"{self.field}: {self.code}"


# ---------------------------------------------------------------- money text


def _digits(text: object) -> str:
    if text is None:
        return ""
    if isinstance(text, bool) or not isinstance(text, (str, int)):
        raise InputError("amount", "INVALID_VALUE")  # floats are refused: they cannot hold paisa exactly
    return str(text).strip().translate(_BANGLA_DIGITS)


def parse_decimal(text: object, *, places: int, field_name: str = "amount") -> Decimal:
    """Decimal text with Bangla or Latin digits and optional thousands or lakh commas. No exponent, no sign."""
    raw = _digits(text)
    if raw == "":
        raise InputError(field_name, "REQUIRED")
    match = _NUMBER.match(raw)
    if match is None:
        # A well-formed negative number is a range problem, anything else is not a number (CST-U02).
        raise InputError(field_name, "OUT_OF_RANGE" if raw.startswith("-") and _NUMBER.match(raw[1:]) else "INVALID_VALUE")
    fraction = match.group("frac") or ""
    if len(fraction) > places:
        raise InputError(field_name, "TOO_PRECISE")
    try:
        return Decimal(match.group("int").replace(",", "") + ("." + fraction if fraction else ""))
    except InvalidOperation as error:  # pragma: no cover - the pattern already guarantees a number
        raise InputError(field_name, "INVALID_VALUE") from error


def parse_money(text: object, field_name: str = "amount", *, allow_zero: bool = False, maximum: int = MAX_EXPENSE_PAISA) -> int:
    """BDT text to integer paisa (11.3, fixes B1). ``"0.29"`` is 29 paisa, never 28."""
    value = parse_decimal(text, places=2, field_name=field_name)
    paisa = int(value * 100)  # exact: value has at most two places
    if paisa < 0 or (paisa == 0 and not allow_zero) or paisa > maximum:
        raise InputError(field_name, "OUT_OF_RANGE")
    return paisa


def parse_percent_bp(text: object, field_name: str) -> int:
    """Percent with at most 2 decimals, as basis points (33.33 -> 3333)."""
    value = parse_decimal(text, places=2, field_name=field_name)
    basis_points = int(value * 100)
    if basis_points > PERCENT_TOTAL_BP:
        raise InputError(field_name, "OUT_OF_RANGE")
    return basis_points


def parse_weight(value: object, field_name: str) -> int:
    raw = _digits(value)
    if raw == "":
        raise InputError(field_name, "REQUIRED")
    if not raw.isdigit():
        raise InputError(field_name, "INVALID_VALUE")
    weight = int(raw)
    if weight > MAX_SHARE_WEIGHT:
        raise InputError(field_name, "OUT_OF_RANGE")
    return weight


def paisa_text(paisa: int) -> str:
    """Integer paisa to the API's decimal string: 120050 -> "1200.50", -30000 -> "-300.00"."""
    sign = "-" if paisa < 0 else ""
    whole, part = divmod(abs(paisa), 100)
    return f"{sign}{whole}.{part:02d}"


def money(paisa: int) -> dict[str, str]:
    return {"amount": paisa_text(paisa), "currency": "BDT"}


def decimal_text(value: Decimal) -> str:
    """A BDT amount rounded half up to the paisa, as text ("8538.42")."""
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------- allocation (13.1, 13.2)


@dataclass(frozen=True)
class Entry:
    participant_id: str
    position: int
    weight: int


@dataclass
class Allocation:
    shares: dict[str, int]
    extra_paisa_to: list[str] = field(default_factory=list)
    inputs: dict[str, str | None] = field(default_factory=dict)


def allocate(amount: int, entries: Sequence[Entry], rotation: int) -> Allocation:
    """Largest remainder with a rotating tie-break (13.1).

    The tie-break orders the entries by ``(rank - rotation) mod n`` where ``rank`` is the entry's place in
    join order among the people sharing this expense, so the extra paisa moves round the group from one
    expense to the next instead of always landing on the same person.
    """
    if amount <= 0:
        raise InputError("amount", "OUT_OF_RANGE")
    if not entries:
        raise InputError("split.entries", "EMPTY")
    total_weight = sum(e.weight for e in entries)
    if total_weight <= 0 or any(e.weight < 0 for e in entries):
        raise InputError("split.entries", "MUST_ADD_UP")
    ordered = sorted(entries, key=lambda e: (e.position, e.participant_id))
    n = len(ordered)
    shares: dict[str, int] = {}
    remainders: list[tuple[int, int, str]] = []
    for rank, entry in enumerate(ordered):
        share, remainder = divmod(amount * entry.weight, total_weight)
        shares[entry.participant_id] = share
        remainders.append((remainder, (rank - rotation) % n, entry.participant_id))
    left = amount - sum(shares.values())
    if not 0 <= left < n:  # pragma: no cover - arithmetic guarantee
        raise LedgerInvariantError("allocation remainder out of range")
    remainders.sort(key=lambda item: (-item[0], item[1]))
    extra = [participant for _, _, participant in remainders[:left]]
    for participant in extra:
        shares[participant] += 1
    if sum(shares.values()) != amount:  # pragma: no cover
        raise LedgerInvariantError("allocated shares do not add up")
    return Allocation(shares=shares, extra_paisa_to=extra)


def split(amount: int, method: str, entries: Sequence[Mapping[str, object]], positions: Mapping[str, int], rotation: int) -> Allocation:
    """One expense's shares for any split method (13.2).

    ``entries`` are the request's split rows: ``{"participant_id": ..., "value": ...}``. ``positions`` gives
    each participant's join position. Validation that participants belong to the ledger is the caller's.
    """
    if method not in SPLIT_METHODS:
        raise InputError("split.method", "INVALID_VALUE")
    if not entries:
        raise InputError("split.entries", "EMPTY")
    seen: set[str] = set()
    for index, row in enumerate(entries):
        pid = str(row.get("participant_id") or "")
        if not pid or pid not in positions:
            raise InputError(f"split.entries[{index}].participant_id", "INVALID_VALUE")
        if pid in seen:
            raise InputError(f"split.entries[{index}].participant_id", "DUPLICATE")
        seen.add(pid)
    ids = [str(row["participant_id"]) for row in entries]

    if method == "EQUAL":
        result = allocate(amount, [Entry(pid, positions[pid], 1) for pid in ids], rotation)
        result.inputs = {pid: None for pid in ids}
        return result
    if method == "SHARES":
        weights = [parse_weight(row.get("value"), f"split.entries[{i}].value") for i, row in enumerate(entries)]
        if sum(weights) <= 0:
            raise InputError("split.entries", "MUST_ADD_UP")
        result = allocate(amount, [Entry(pid, positions[pid], w) for pid, w in zip(ids, weights, strict=True)], rotation)
        result.inputs = {pid: str(w) for pid, w in zip(ids, weights, strict=True)}
        return result
    if method == "PERCENT":
        points = [parse_percent_bp(row.get("value"), f"split.entries[{i}].value") for i, row in enumerate(entries)]
        if sum(points) != PERCENT_TOTAL_BP:
            raise InputError("split.entries", "MUST_ADD_UP")
        result = allocate(amount, [Entry(pid, positions[pid], bp) for pid, bp in zip(ids, points, strict=True)], rotation)
        result.inputs = {pid: f"{bp // 100}.{bp % 100:02d}" for pid, bp in zip(ids, points, strict=True)}
        return result
    exact = [parse_money(row.get("value"), f"split.entries[{i}].value", allow_zero=True) for i, row in enumerate(entries)]
    if sum(exact) != amount:
        raise InputError("split.entries", "MUST_ADD_UP")
    return Allocation(shares=dict(zip(ids, exact, strict=True)), extra_paisa_to=[], inputs={pid: paisa_text(p) for pid, p in zip(ids, exact, strict=True)})


def payers(amount: int, rows: Sequence[Mapping[str, object]], known: Iterable[str]) -> dict[str, int]:
    """Payer amounts: each > 0, adding up to the expense (13.2, CS-B4)."""
    allowed = set(known)
    if not rows:
        raise InputError("payers", "EMPTY")
    result: dict[str, int] = {}
    for index, row in enumerate(rows):
        pid = str(row.get("participant_id") or "")
        if pid not in allowed:
            raise InputError(f"payers[{index}].participant_id", "INVALID_VALUE")
        if pid in result:
            raise InputError(f"payers[{index}].participant_id", "DUPLICATE")
        result[pid] = parse_money(row.get("amount"), f"payers[{index}].amount")
    if sum(result.values()) != amount:
        raise InputError("payers", "MUST_ADD_UP")
    return result


# ---------------------------------------------------------------- balances (13.3, 13.4)


@dataclass(frozen=True)
class ExpenseFigures:
    payers: Mapping[str, int]
    shares: Mapping[str, int]


@dataclass(frozen=True)
class SettlementFigures:
    from_id: str
    to_id: str
    amount: int
    state: str


@dataclass
class Position:
    paid: int = 0
    share: int = 0
    confirmed_sent: int = 0
    confirmed_received: int = 0
    pending_outgoing: int = 0
    pending_incoming: int = 0

    @property
    def balance(self) -> int:
        return self.paid - self.share + self.confirmed_sent - self.confirmed_received


def positions(
    participants: Iterable[str],
    expenses: Iterable[ExpenseFigures],
    settlements: Iterable[SettlementFigures],
    guardian_of: Mapping[str, str] | None = None,
) -> dict[str, Position]:
    """Paid, share and confirmed settlements per participant; pending amounts reported beside (CS-03).

    A companion's share is counted for their guardian (13.11); the companion keeps no balance of their own.
    """
    guardian = guardian_of or {}
    table: dict[str, Position] = {pid: Position() for pid in participants}

    def row(pid: str) -> Position:
        return table.setdefault(guardian.get(pid, pid), Position())

    for expense in expenses:
        for pid, paid in expense.payers.items():
            row(pid).paid += paid
        for pid, share in expense.shares.items():
            row(pid).share += share
    for settlement in settlements:
        if settlement.state == "CONFIRMED":
            row(settlement.from_id).confirmed_sent += settlement.amount
            row(settlement.to_id).confirmed_received += settlement.amount
        elif settlement.state == "PENDING":
            row(settlement.from_id).pending_outgoing += settlement.amount
            row(settlement.to_id).pending_incoming += settlement.amount
    if sum(p.balance for p in table.values()) != 0:
        raise LedgerInvariantError("confirmed balances do not sum to zero")
    return table


def net_balances(
    participants: Iterable[str],
    expenses: Iterable[ExpenseFigures],
    settlements: Iterable[SettlementFigures],
    guardian_of: Mapping[str, str] | None = None,
) -> dict[str, int]:
    return {pid: p.balance for pid, p in positions(participants, expenses, settlements, guardian_of).items()}


def creditors_and_debtors(net: Mapping[str, int], order: Mapping[str, int]) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """Creditors (> 0) and debtors (< 0) by amount, largest first, then join position (13.4)."""
    creditors = sorted(((p, v) for p, v in net.items() if v > 0), key=lambda x: (-x[1], order.get(x[0], 0)))
    debtors = sorted(((p, v) for p, v in net.items() if v < 0), key=lambda x: (x[1], order.get(x[0], 0)))
    return creditors, debtors


# ---------------------------------------------------------------- fewest transfers (13.7)


@dataclass(frozen=True)
class Transfer:
    from_id: str
    to_id: str
    amount: int


def _greedy(items: Sequence[tuple[str, int, int]]) -> list[Transfer]:
    """items: (participant, value, position). Largest debtor pays largest creditor; equal amounts: later position first."""
    creditor_ids = [p for p, _, _ in sorted((i for i in items if i[1] > 0), key=lambda i: (-i[1], -i[2]))]
    debtor_ids = [p for p, _, _ in sorted((i for i in items if i[1] < 0), key=lambda i: (i[1], -i[2]))]
    left = {p: abs(v) for p, v, _ in items}
    out: list[Transfer] = []
    i = j = 0
    while i < len(debtor_ids) and j < len(creditor_ids):
        debtor, creditor = debtor_ids[i], creditor_ids[j]
        amount = min(left[debtor], left[creditor])
        out.append(Transfer(debtor, creditor, amount))
        left[debtor] -= amount
        left[creditor] -= amount
        if left[debtor] == 0:
            i += 1
        if left[creditor] == 0:
            j += 1
    return out


def minimise_transfers(net: Mapping[str, int], order: Mapping[str, int]) -> tuple[list[Transfer], bool]:
    """Fewest transfers that zero every balance: exact up to 16 non-zero balances, greedy above (13.7.2).

    Returns ``(transfers, optimal)``. The minimum is ``k - g`` where ``g`` is the largest number of disjoint
    zero-sum groups; a subset dynamic programme finds that partition, then each group of ``m`` people is
    settled with ``m - 1`` transfers.
    """
    if sum(net.values()) != 0:
        raise LedgerInvariantError("balances do not sum to zero")
    items = sorted(((p, v, order.get(p, 0)) for p, v in net.items() if v != 0), key=lambda i: (i[2], i[0]))
    k = len(items)
    if k == 0:
        return [], True
    if k > EXACT_LIMIT:
        return _greedy(items), False

    size = 1 << k
    total = [0] * size
    best = [0] * size
    pick = [0] * size
    for mask in range(1, size):
        low = (mask & -mask).bit_length() - 1
        total[mask] = total[mask & (mask - 1)] + items[low][1]
        best_value, best_index = -1, -1
        for i in range(k - 1, -1, -1):  # ties: the highest index (see the module docstring)
            if mask >> i & 1:
                value = best[mask & ~(1 << i)]
                if value > best_value:
                    best_value, best_index = value, i
        best[mask] = best_value + (1 if total[mask] == 0 else 0)
        pick[mask] = best_index

    groups: list[list[tuple[str, int, int]]] = []
    current: list[tuple[str, int, int]] = []
    mask = size - 1
    while mask:
        i = pick[mask]
        current.append(items[i])
        mask &= ~(1 << i)
        if total[mask] == 0:
            groups.append(current)
            current = []
    transfers = [t for group in groups for t in _greedy(group)]
    if len(transfers) != k - best[size - 1]:  # pragma: no cover - property of the construction
        raise LedgerInvariantError("transfer count does not match the optimum")
    return transfers, True


# ---------------------------------------------------------------- settlements (13.5)


def pair_debt(transfers: Iterable[Transfer], from_id: str, to_id: str) -> int:
    return sum(t.amount for t in transfers if t.from_id == from_id and t.to_id == to_id)


def overpays(amount: int, from_id: str, to_id: str, net: Mapping[str, int], transfers: Iterable[Transfer]) -> int | None:
    """The confirmed debt the payment is measured against, when ``amount`` exceeds it; ``None`` otherwise."""
    owed = max(pair_debt(transfers, from_id, to_id), -net.get(from_id, 0), 0)
    return owed if amount > owed else None


# ---------------------------------------------------------------- budget comparison (13.9, 16.2)

_TWO = Decimal("0.01")


@dataclass(frozen=True)
class Normalised:
    group_low: Decimal
    group_high: Decimal
    person_trip_low: Decimal
    person_trip_high: Decimal
    person_day_low: Decimal | None
    person_day_high: Decimal | None


def normalise(basis: str, low: Decimal, high: Decimal, days: int | None, party: int) -> Normalised:
    """One planned range in all three bases (16.2 table); exact ``Decimal``."""
    if basis not in BASES:
        raise InputError("basis", "INVALID_VALUE")
    if party <= 0:
        raise InputError("party_size", "OUT_OF_RANGE")
    if basis == "PER_PERSON_PER_DAY":
        if not days:
            raise InputError("basis", "DATES_REQUIRED")
        return Normalised(low * days * party, high * days * party, low * days, high * days, low, high)
    if basis == "PER_PERSON_PER_TRIP":
        per_day = (low / days, high / days) if days else (None, None)
        return Normalised(low * party, high * party, low, high, per_day[0], per_day[1])
    per_day_group = (low / (party * days), high / (party * days)) if days else (None, None)
    return Normalised(low, high, low / party, high / party, per_day_group[0], per_day_group[1])


def status_against(actual: Decimal, low: Decimal, high: Decimal) -> str:
    if actual < low:
        return "below_range"
    if actual > high:
        return "above_range"
    return "within_range"


# ---------------------------------------------------------------- currency (Phase 5, CS-E2)


def convert(original_minor: int, exponent: int, rate: Decimal) -> int:
    """Foreign minor units at a frozen rate (BDT per unit) to paisa, half up (10.9). Never re-run on stored rows."""
    if original_minor <= 0 or exponent < 0 or exponent > 4 or rate <= 0:
        raise InputError("original", "OUT_OF_RANGE")
    bdt = Decimal(original_minor) / (Decimal(10) ** exponent) * rate
    paisa = int((bdt * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if not 0 < paisa <= MAX_EXPENSE_PAISA:
        raise InputError("amount", "OUT_OF_RANGE")
    return paisa


def quantize_bdt(value: Decimal) -> Decimal:
    return value.quantize(_TWO, rounding=ROUND_HALF_UP)
