"""Cost Splitter engine: CST-U, CST-R, CST-N, CST-S, CST-B and CST-C (Features/Cost-Splitter-System-Design.md 18).

The vectors live in ``ledger_examples.json`` and are shared with the TypeScript port
(``frontend/src/features/ledgers/engine.test.ts``), so both engines are held to the same answers.
"""

from __future__ import annotations

import ast
import json
import random
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.ledgers import engine as E

EXAMPLES = json.loads((Path(__file__).parent / "ledger_examples.json").read_text(encoding="utf-8"))
LEDGERS = Path(__file__).resolve().parents[1] / "app" / "ledgers"


def _as_set(transfers: list[E.Transfer]) -> list[tuple[str, str, int]]:
    return sorted((t.from_id, t.to_id, t.amount) for t in transfers)


# ---------------------------------------------------------------- CST-U01..U03: parsing money


@pytest.mark.parametrize("case", EXAMPLES["parse"], ids=lambda c: f"{c['id']}:{c['text']}")
def test_parse_money(case: dict[str, Any]) -> None:
    if "error" in case:
        with pytest.raises(E.InputError) as error:
            E.parse_money(case["text"])
        assert error.value.code == case["error"]
    else:
        assert E.parse_money(case["text"]) == case["paisa"]


def test_cst_u03_no_binary_float_on_the_way() -> None:
    assert 0.29 * 100 != 29  # the trap a float parser falls into
    assert E.parse_money("0.29") == 29
    with pytest.raises(E.InputError):
        E.parse_money(0.29)  # type: ignore[arg-type]  # a JSON float is refused outright


def test_paisa_text_round_trips() -> None:
    for paisa in (0, 1, 29, 120050, 100_000_000, -30000):
        text = E.paisa_text(paisa)
        assert text == f"{'-' if paisa < 0 else ''}{abs(paisa) // 100}.{abs(paisa) % 100:02d}"
        if paisa > 0:
            assert E.parse_money(text) == paisa


# ---------------------------------------------------------------- CST-U04, CST-U05: independence


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_cst_u04_engine_is_pure() -> None:
    imported = _imports(LEDGERS / "engine.py")
    forbidden = ("sqlalchemy", "fastapi", "httpx", "app.")
    assert not [name for name in imported if name.startswith(forbidden)], imported


def test_cst_u05_only_tour_link_imports_tours() -> None:
    offenders = [p.name for p in LEDGERS.glob("*.py") if p.name != "tour_link.py" and any(n == "app.tours" or n.startswith("app.tours.") for n in _imports(p))]
    assert offenders == []


def test_ledgers_never_call_the_planner_engine() -> None:
    """Constraint 6: the splitter reads a brief and labels; it never estimates."""
    for path in LEDGERS.glob("*.py"):
        imported = _imports(path)
        assert not any(n.startswith(("app.planner.engine", "app.planner.catalogue", "app.planner.service")) for n in imported), path.name


# ---------------------------------------------------------------- CST-R01..R09: splits and rounding


@pytest.mark.parametrize("case", EXAMPLES["splits"], ids=lambda c: c["id"])
def test_splits(case: dict[str, Any]) -> None:
    entries = [{"participant_id": pid, "value": value} for pid, value in case["entries"]]
    if "error" in case:
        with pytest.raises(E.InputError) as error:
            E.split(case["amount"], case["method"], entries, EXAMPLES["positions"], case["rotation"])
        assert error.value.code == case["error"]
        return
    result = E.split(case["amount"], case["method"], entries, EXAMPLES["positions"], case["rotation"])
    assert result.shares == case["shares"]
    assert sum(result.shares.values()) == case["amount"]


def test_extra_paisa_is_named() -> None:
    result = E.split(100000, "EQUAL", [{"participant_id": p} for p in "ABC"], {"A": 0, "B": 1, "C": 2}, 0)
    assert result.extra_paisa_to == ["A"]


def test_rotation_moves_the_extra_paisa_round_the_group() -> None:
    got = [E.split(100, "EQUAL", [{"participant_id": p} for p in "ABC"], {"A": 0, "B": 1, "C": 2}, r).extra_paisa_to[0] for r in range(3)]
    assert got == ["A", "B", "C"]


def test_rotation_uses_rank_not_raw_position() -> None:
    """Positions in a ledger have gaps (people leave); the tie-break uses each person's rank in this split."""
    result = E.split(100, "EQUAL", [{"participant_id": "X"}, {"participant_id": "Y"}, {"participant_id": "Z"}], {"X": 4, "Y": 9, "Z": 17}, 1)
    assert result.extra_paisa_to == ["Y"]


@settings(max_examples=300, deadline=None)
@given(amount=st.integers(min_value=1, max_value=E.MAX_EXPENSE_PAISA), weights=st.lists(st.integers(min_value=0, max_value=99), min_size=1, max_size=31), rotation=st.integers(min_value=0, max_value=10_000))
def test_cst_r09_shares_always_add_up_and_stay_within_a_paisa(amount: int, weights: list[int], rotation: int) -> None:
    if sum(weights) == 0:
        weights[0] = 1
    entries = [E.Entry(f"p{i}", i, w) for i, w in enumerate(weights)]
    result = E.allocate(amount, entries, rotation)
    assert sum(result.shares.values()) == amount
    total = sum(weights)
    for entry in entries:
        exact = Decimal(amount * entry.weight) / total
        assert abs(Decimal(result.shares[entry.participant_id]) - exact) < 1


def test_split_refuses_bad_entries() -> None:
    positions = {"A": 0, "B": 1}
    with pytest.raises(E.InputError) as dup:
        E.split(100, "EQUAL", [{"participant_id": "A"}, {"participant_id": "A"}], positions, 0)
    assert dup.value.code == "DUPLICATE"
    with pytest.raises(E.InputError) as stranger:
        E.split(100, "EQUAL", [{"participant_id": "Q"}], positions, 0)
    assert stranger.value.field == "split.entries[0].participant_id"
    with pytest.raises(E.InputError) as weight:
        E.split(100, "SHARES", [{"participant_id": "A", "value": "100"}], positions, 0)
    assert weight.value.code == "OUT_OF_RANGE"
    with pytest.raises(E.InputError) as payers:
        E.payers(100, [{"participant_id": "A", "amount": "0.60"}], positions)
    assert payers.value.code == "MUST_ADD_UP"


# ---------------------------------------------------------------- CST-N, CST-S: balances and transfers


@pytest.mark.parametrize("case", EXAMPLES["balances"], ids=lambda c: c["id"])
def test_balances_and_transfers(case: dict[str, Any]) -> None:
    order = {p: i for i, p in enumerate(case["participants"])}
    table = E.positions(
        case["participants"],
        [E.ExpenseFigures(x["payers"], x["shares"]) for x in case["expenses"]],
        [E.SettlementFigures(a, b, amount, state) for a, b, amount, state in case["settlements"]],
    )
    net = {p: row.balance for p, row in table.items()}
    assert net == case["net"]
    for person, pending in case.get("pending_outgoing", {}).items():
        assert table[person].pending_outgoing == pending  # beside the balance, never inside it (CS-03)
    transfers, optimal = E.minimise_transfers(net, order)
    assert _as_set(transfers) == sorted(tuple(t) for t in case["transfers"])
    if "optimal" in case:
        assert optimal is case["optimal"]


@pytest.mark.parametrize("case", EXAMPLES["transfers"], ids=lambda c: c["id"])
def test_minimum_transfers(case: dict[str, Any]) -> None:
    order = {p: i for i, p in enumerate(sorted(case["net"]))}
    transfers, optimal = E.minimise_transfers(case["net"], order)
    assert _as_set(transfers) == sorted(tuple(t) for t in case["transfers"])
    assert optimal is case["optimal"]


def test_cst_s02_greedy_alone_needs_four() -> None:
    net = {"A": 60000, "B": 40000, "C": -30000, "D": -30000, "E": -40000}
    greedy = E._greedy([(p, v, i) for i, (p, v) in enumerate(net.items())])
    exact, _ = E.minimise_transfers(net, {p: i for i, p in enumerate(net)})
    assert len(greedy) == 4 and len(exact) == 3


def test_cst_s05_large_group_falls_back_to_greedy() -> None:
    rnd = random.Random(5)  # noqa: S311  # test data, not secrets
    values = [rnd.randint(1, 50_000) * rnd.choice((-1, 1)) for _ in range(19)]
    values.append(-sum(values))
    net = {f"p{i}": v for i, v in enumerate(values) if v != 0}
    transfers, optimal = E.minimise_transfers(net, {p: i for i, p in enumerate(net)})
    assert optimal is False and len(transfers) <= len(net) - 1
    _apply(net, transfers)


def _apply(net: dict[str, int], transfers: list[E.Transfer]) -> None:
    left = dict(net)
    for t in transfers:
        assert t.amount > 0
        left[t.from_id] += t.amount
        left[t.to_id] -= t.amount
    assert all(v == 0 for v in left.values())


@cache
def _brute_minimum(values: tuple[int, ...]) -> int:
    k = len(values)

    @cache
    def groups(mask: int) -> int:
        if mask == 0:
            return 0
        best, low, sub = 0, mask & -mask, mask
        while sub:
            if sub & low and sum(values[i] for i in range(k) if sub >> i & 1) == 0:
                best = max(best, 1 + groups(mask & ~sub))
            sub = (sub - 1) & mask
        return best

    return k - groups((1 << k) - 1)


@settings(max_examples=400, deadline=None)
@given(st.lists(st.integers(min_value=-6, max_value=6).filter(lambda v: v != 0), min_size=1, max_size=9))
def test_cst_s07_exact_minimum_and_determinism(values: list[int]) -> None:
    values = [v * 50 for v in values]
    values.append(-sum(values))
    net = {f"p{i}": v for i, v in enumerate(values) if v != 0}
    order = {p: i for i, p in enumerate(net)}
    first, optimal = E.minimise_transfers(net, order)
    again, _ = E.minimise_transfers(dict(reversed(list(net.items()))), order)
    assert first == again  # same nets, same transfers, whatever the input order
    _apply(net, first)
    assert optimal and len(first) <= max(len(net) - 1, 0)
    assert len(first) == _brute_minimum(tuple(net.values()))


def test_unbalanced_nets_raise_not_assert() -> None:
    with pytest.raises(E.LedgerInvariantError):
        E.minimise_transfers({"A": 1, "B": 0}, {"A": 0, "B": 1})


def test_companion_share_counts_for_the_guardian() -> None:
    table = E.positions(["G", "K", "P"], [E.ExpenseFigures({"P": 900}, {"G": 300, "K": 300, "P": 300})], [], {"K": "G"})
    assert table["G"].balance == -600 and table["K"].balance == 0 and table["P"].balance == 600


def test_overpay_is_measured_against_the_confirmed_debt() -> None:
    net = {"Rafi": 120000, "Nila": -120000}
    transfers, _ = E.minimise_transfers(net, {"Rafi": 0, "Nila": 1})
    assert E.overpays(120000, "Nila", "Rafi", net, transfers) is None
    assert E.overpays(150000, "Nila", "Rafi", net, transfers) == 120000
    assert E.overpays(100, "Rafi", "Nila", net, transfers) == 0  # B3: allowed with acknowledgement


# ---------------------------------------------------------------- CST-B: budget basis (CS-05)


@pytest.mark.parametrize("case", EXAMPLES["budget"], ids=lambda c: c["id"])
def test_budget_basis(case: dict[str, Any]) -> None:
    low, high = Decimal(case["low"]), Decimal(case["high"])
    if "error" in case:
        with pytest.raises(E.InputError) as error:
            E.normalise(case["basis"], low, high, case["days"], case["party"])
        assert error.value.code == case["error"]
        return
    n = E.normalise(case["basis"], low, high, case["days"], case["party"])
    q = E.quantize_bdt
    assert [str(q(n.group_low)), str(q(n.group_high))] == case["group"]
    assert [str(q(n.person_trip_low)), str(q(n.person_trip_high))] == case["person_trip"]
    assert n.person_day_low is not None and n.person_day_high is not None
    assert [str(q(n.person_day_low)), str(q(n.person_day_high))] == case["person_day"]
    if "actual_paisa" in case:
        actual = Decimal(case["actual_paisa"]) / 100
        assert E.decimal_text(actual / case["party"]) == case["average_trip"]
        assert E.decimal_text(actual / (case["party"] * case["days"])) == case["average_day"]
        assert E.status_against(actual, n.group_low, n.group_high) == case["status"]
        assert E.decimal_text(n.group_high - actual) == case["remaining_high"]


# ---------------------------------------------------------------- CST-C: currency (Phase 5)


@pytest.mark.parametrize("case", EXAMPLES["currency"], ids=lambda c: c["id"])
def test_currency(case: dict[str, Any]) -> None:
    assert E.convert(case["minor"], case["exponent"], Decimal(case["rate"])) == case["paisa"]


def test_convert_rounds_half_up() -> None:
    assert E.convert(1, 2, Decimal("0.5")) == 1  # 0.005 BDT = 0.5 paisa -> 1
    with pytest.raises(E.InputError):
        E.convert(1, 2, Decimal(0))
