"""#184: participant names in one ledger must tell people apart.

The rule itself needs no database: `name_key` (the member app's `nameKey` uses the same steps) and
`refuse_repeated_names`. The API-level create, add and rename steps are in tests/test_ledger_issues.py.
"""

from __future__ import annotations

import pytest

from app.errors import ApiError
from app.ledgers.service import name_key, refuse_repeated_names


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Rafi", " rafi "),
        ("Rafi", "RAFI"),
        ("Rafi  Ahmed", "rafi ahmed"),
        ("Cafe\u0301", "Café"),
        ("রফি", " রফি"),
    ],
)
def test_names_that_look_the_same_have_the_same_key(a: str, b: str) -> None:
    assert name_key(a) == name_key(b)


@pytest.mark.parametrize(("a", "b"), [("Rafi", "Rafi Ahmed"), ("Rafi", "Rafiq"), ("রফি", "রফিক")])
def test_names_that_tell_people_apart_have_different_keys(a: str, b: str) -> None:
    assert name_key(a) != name_key(b)


def test_a_name_repeated_within_one_request_is_refused_on_its_own_field() -> None:
    with pytest.raises(ApiError) as caught:
        refuse_repeated_names(
            [
                ("placeholders[0].label", "Rafi"),
                ("placeholders[1].label", "Tania"),
                ("placeholders[2].label", " rafi "),
            ],
            ["Shahriar"],
        )
    assert caught.value.code == "DUPLICATE_NAME" and caught.value.status_code == 409
    assert caught.value.field_errors == [
        {"field": "placeholders[2].label", "code": "DUPLICATE_NAME"}
    ]


def test_a_name_already_in_the_ledger_is_refused() -> None:
    with pytest.raises(ApiError) as caught:
        refuse_repeated_names([("label", "nila")], ["Shahriar", "Nila"])
    assert caught.value.field_errors == [{"field": "label", "code": "DUPLICATE_NAME"}]


def test_distinct_names_pass() -> None:
    refuse_repeated_names(
        [("placeholders[0].label", "Rafi"), ("placeholders[1].label", "Tania")], ["Shahriar"]
    )
