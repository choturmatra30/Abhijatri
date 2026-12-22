"""#185: no receipt can be attached until the receipt upload pipeline exists.

`build_draft` is the one place a create, an edit, a correction and the legacy route all pass through, and
it refuses `receipt_object` before it reads the database, so this runs without PostgreSQL. The API-level
steps from the issue are in tests/test_ledger_issues.py.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from app.errors import ApiError
from app.ledgers import schemas as S
from app.ledgers import service


def draft(body: Any, existing: Any = None) -> Any:
    unused: Any = None  # never reached: the receipt check comes first
    return service.build_draft(
        unused, unused, {}, body, author=unused, rotation=0, existing=existing
    )


@pytest.mark.parametrize("value", ["../not-a-real-object/anything.jpg", "x"])
def test_a_new_expense_with_a_receipt_object_is_refused(value: str) -> None:
    body = S.ExpenseCreate(
        client_id=uuid.uuid4(),
        description="Hotel",
        amount="4200",
        category="food",
        receipt_object=value,
    )
    with pytest.raises(ApiError) as caught:
        draft(body)
    assert caught.value.code == "VALIDATION_FAILED"
    assert caught.value.field_errors == [{"field": "receipt_object", "code": "NOT_SUPPORTED"}]


def test_an_edit_that_sets_a_receipt_object_is_refused() -> None:
    body = S.ExpenseEdit(expected_version=1, receipt_object="other-user/receipt.jpg")
    with pytest.raises(ApiError) as caught:
        draft(body, existing=object())
    assert caught.value.field_errors == [{"field": "receipt_object", "code": "NOT_SUPPORTED"}]
