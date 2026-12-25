"""#322: ``/verifications/mine`` tells a rejected member why, until when they may appeal, and when to apply again."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
import test_auth as support
import test_tours as tours
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import VerificationCase

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration


def test_a_rejection_comes_with_its_reason_and_appeal_deadline(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    import test_admin as admin

    member = admin.staff_client(client, postgres_session, fake, "nila@example.com", None, "203.0.113.120", aal="aal1")
    uid = uuid.UUID(str(fake.users["nila@example.com"]["id"]))
    assert member.get("/api/v1/verifications/mine").json()["appeal"] is None
    decided = datetime.now(UTC) - timedelta(days=2)
    case = VerificationCase(applicant_user_id=uid, state="rejected", decision_reason="use-new-form", decided_at=decided)
    postgres_session.add(case)
    postgres_session.commit()

    view = member.get("/api/v1/verifications/mine").json()
    assert view["case"]["state"] == "rejected" and view["case"]["decision_reason"]["bn"] and view["case"]["decision_reason"]["en"]
    [listed] = member.get("/api/v1/appeals/mine").json()["appealable"]
    assert view["appeal"] == {"deadline_at": listed["deadline_at"], "open": True, "state": None} and listed["open"] is True

    case.decided_at = decided - timedelta(days=60)
    postgres_session.commit()
    assert member.get("/api/v1/verifications/mine").json()["appeal"]["open"] is False

    case.decided_at = decided
    postgres_session.commit()
    sent = member.post("/api/v1/appeals", json={"target_type": "verification_case", "target_id": str(case.id), "reason": "My document was valid and the photo was clear."})
    assert sent.status_code == 201, sent.text
    appeal = member.get("/api/v1/verifications/mine").json()["appeal"]
    assert appeal["open"] is False and appeal["state"] == "received"


def test_a_verified_member_has_no_appeal(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    assert tours.verified(client, postgres_session, fake, "ok@example.com", "203.0.113.121").get("/api/v1/verifications/mine").json()["appeal"] is None
