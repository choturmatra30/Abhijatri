"""#267: after a trip. The prompt and the pending flag, everyone's consent, places visited, planned against actual,
the quick cost form, and the staff queue that may turn a report into a draft community price."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import planner_support as P
import pytest
import test_admin as admin
import test_auth as support
import test_ledgers_api as L
import test_tourmate_backend as T
import test_tours as tours
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ledgers.models import Ledger, LedgerFeedbackCandidate
from app.models import AuditEvent
from app.places.models import DestinationPlace
from app.planner.models import PlannerPriceRecord, TripBrief
from app.planner.rules import SourceType
from app.planner.service import today
from app.planner.texts import source_label
from app.tours import policy as tour_policy

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001
pytestmark = pytest.mark.integration

FORM = "/api/v1/trip-costs"
QUEUE = "/api/v1/admin/cost-candidates"
MEMBERS = ("owner", "nila", "mitu")


def feedback(g: L.Group, who: str, action: str, **extra: Any) -> Any:
    return g.browsers[who].post(g.url("/feedback"), json={"action": action, **extra})


def state(g: L.Group, who: str = "owner") -> dict[str, Any]:
    got = g.browsers[who].get(g.url("/feedback"))
    assert got.status_code == 200, got.text
    return got.json()


def pending(g: L.Group, who: str) -> bool:
    shown = g.summary(who)["ledger"]["post_trip_pending"]
    listed = g.browsers[who].get("/api/v1/ledgers").json()["items"]
    assert next(i for i in listed if i["id"] == g.ledger_id)["post_trip_pending"] is shown
    return shown


def close(g: L.Group) -> None:
    done = g.browsers["owner"].post(g.url("/close"), json={"confirm_unsettled": True})
    assert done.status_code == 200, done.text


def candidates(session: Session) -> list[LedgerFeedbackCandidate]:
    session.expire_all()
    return list(session.scalars(select(LedgerFeedbackCandidate)))


def place(session: Session, destination_id: uuid.UUID, slug: str = "lake", *, published: bool = True) -> DestinationPlace:
    row = DestinationPlace(
        destination_id=destination_id, slug=slug, place_type="nature", name_bn="লেক", name_en=slug.title(), summary_bn="ক", summary_en="a", latitude=24.1, longitude=91.1,
        source_type="COMMUNITY_REPORT", source_ref="https://example.org", publisher="Team", effective_on=today(), verified_on=today(), licence="CC BY 4.0", researcher="Tester", is_published=published,
    )
    session.add(row)
    session.commit()
    return row


def dated_ledger(client: TestClient, session: Session, fake: support.FakeGoTrue, *, days: int = 3) -> L.Group:
    g = L.make_group("STANDALONE", client, session, fake)
    start = today() - timedelta(days=days)
    body = {"expected_version": g.summary()["ledger"]["version"], "start_date": start.isoformat(), "end_date": (start + timedelta(days=days - 1)).isoformat()}
    assert g.browsers["owner"].patch(g.url(), json=body).status_code == 200
    g.first_day = start.isoformat()
    return g


def moderator(client: TestClient, session: Session, fake: support.FakeGoTrue) -> TestClient:
    return admin.staff_client(client, session, fake, "costs-mod@example.com", "moderator", "203.0.113.70")


def quick(where: uuid.UUID, **overrides: Any) -> dict[str, Any]:
    start = today() - timedelta(days=10)
    body: dict[str, Any] = {
        "destination_id": str(where), "start_date": start.isoformat(), "end_date": (start + timedelta(days=2)).isoformat(), "party_size": 4,
        "totals": {"food": 6000, "accommodation": 9000, "intercity_transport": 8000},
    }
    return body | overrides


# ---------------------------------------------------------------- the prompt and the flag


def test_a_completed_tour_asks_the_organiser_once_and_flags_the_ledger_for_members(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = L.make_group("TOUR", client, postgres_session, fake)
    L.add(g)
    assert not pending(g, "owner")
    row = T._tour(postgres_session, str(g.tour_public_id))
    T._tick(tour_policy.start_instant(row.start_date) + timedelta(hours=1))
    done = tour_policy.end_instant(row.end_date) + timedelta(hours=1)
    T._tick(done)
    T._tick(done + timedelta(minutes=5))
    asked = T._events(postgres_session, "ledger.share_costs")
    assert [e.payload["user_id"] for e in asked] == [str(g.uid["owner"])]
    assert all(pending(g, who) for who in MEMBERS)
    outsider = tours.verified(client, postgres_session, fake, "outsider@example.com", "203.0.113.90")
    assert outsider.get(g.url("/feedback")).status_code == 404
    close(g)  # closing it afterwards does not ask again
    assert len(T._events(postgres_session, "ledger.share_costs")) == 1


def test_closing_a_standalone_ledger_asks_its_owner_once(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = dated_ledger(client, postgres_session, fake)
    L.add(g)
    close(g)
    assert g.browsers["owner"].post(g.url("/reopen"), json={}).status_code == 200
    assert not pending(g, "nila")
    close(g)
    assert len(T._events(postgres_session, "ledger.share_costs")) == 1
    assert pending(g, "nila")


def test_one_no_removes_the_flag_and_the_offer_and_stores_nothing(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    spot = place(postgres_session, cat.destination.id)
    g = dated_ledger(client, postgres_session, fake)
    L.add(g)
    close(g)
    assert feedback(g, "nila", "DECLINE").status_code == 403  # before an offer only an organiser answers
    assert feedback(g, "nila", "AGREE").status_code == 409
    offered = feedback(g, "owner", "OFFER", destination_id=str(cat.destination.id), place_ids=[str(spot.id)])
    assert offered.status_code == 200, offered.text
    assert feedback(g, "nila", "DECLINE").status_code == 200
    assert not any(pending(g, who) for who in MEMBERS)
    assert state(g) | {"destinations": []} == {"pending": False, "outcome": "DECLINED", "offered": False, "agreed": 0, "needed": 3, "you_agreed": False, "blocked": None, "destinations": [], "place_ids": []}
    assert feedback(g, "owner", "OFFER").status_code == 409
    ledger = postgres_session.get(Ledger, uuid.UUID(g.ledger_id), populate_existing=True)
    assert ledger is not None and (ledger.feedback_destination_id, ledger.feedback_place_ids) == (None, [])
    assert candidates(postgres_session) == []


def test_an_organiser_can_say_no_on_a_completed_tour_without_closing_the_ledger(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = L.make_group("TOUR", client, postgres_session, fake)
    assert feedback(g, "owner", "DECLINE").status_code == 409  # the trip is not over
    tour = T._tour(postgres_session, str(g.tour_public_id))
    tour.lifecycle = "COMPLETED"
    postgres_session.commit()
    L.add(g)
    assert feedback(g, "owner", "OFFER").status_code == 409  # totals could still change: close first
    assert feedback(g, "owner", "DECLINE").status_code == 200
    assert not pending(g, "mitu")


def test_reopening_withdraws_an_open_offer(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = dated_ledger(client, postgres_session, fake)
    L.add(g)
    close(g)
    assert feedback(g, "owner", "OFFER").status_code == 200
    assert g.browsers["owner"].post(g.url("/reopen"), json={}).status_code == 200
    L.add(g, amount="300")
    close(g)
    now = state(g, "nila")
    assert (now["offered"], now["agreed"], now["pending"]) == (False, 0, True)


# ---------------------------------------------------------------- sharing


def test_everyone_agrees_and_the_totals_reach_staff(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    lake, hill = place(postgres_session, cat.destination.id), place(postgres_session, cat.destination.id, "hill")
    g = dated_ledger(client, postgres_session, fake)
    L.add(g, amount="900.50")
    L.add(g, amount="99.50", description="Secret tea stall")
    L.add(g, amount="3000", category="accommodation")
    L.add(g, amount="600", category="local_transport")
    L.add(g, amount="2400", category="intercity_transport")
    brief = TripBrief(owner_user_id=g.uid["owner"], destination_id=cat.destination.id, title="Plan", inputs={}, rules_version="planner-rules-1.0.0", catalogue_version="x", estimate=client.post("/api/v1/planner/estimates", json=P.trip(cat, party=3)).json())
    postgres_session.add(brief)
    postgres_session.commit()
    version = g.summary()["ledger"]["version"]
    assert g.browsers["owner"].put(g.url("/plan"), json={"expected_version": version, "source": "TRIP_BRIEF", "brief_id": str(brief.id)}).status_code == 200
    close(g)

    shown = g.browsers["mitu"].get(g.url("/plan/comparison")).json()["by_category"]
    transport = next(r for r in shown if r["group"] == "transport")
    assert transport["actual"] == "3000.00" and float(transport["difference"]) == 3000 - float(transport["planned"]["expected"])

    assert state(g)["destinations"][0]["name_en"] == "Testpur"
    assert feedback(g, "owner", "OFFER", place_ids=[str(lake.id)]).status_code == 200
    assert (state(g, "nila")["agreed"], state(g, "nila")["needed"]) == (1, 3)
    assert feedback(g, "nila", "AGREE", place_ids=[str(hill.id)]).status_code == 200
    assert candidates(postgres_session) == [] and pending(g, "mitu")
    assert feedback(g, "mitu", "AGREE").status_code == 200
    assert not pending(g, "mitu") and state(g)["outcome"] == "SHARED"
    assert feedback(g, "owner", "OFFER").status_code == 409  # never shared twice

    staff = moderator(client, postgres_session, fake)
    item = staff.get(QUEUE).json()["items"][0]
    assert item["origin"] == "LEDGER" and item["destination"]["id"] == str(cat.destination.id)
    assert (item["days"], item["party_size"], item["total_bdt"], item["per_person_day_bdt"]) == (3, 3, 7000, 778)
    assert {r["group"]: r["total_bdt"] for r in item["groups"] if r["total_bdt"]} == {"transport": 3000, "accommodation": 3000, "food": 1000}
    assert {r["category"]: r["total_bdt"] for r in item["categories"]} == {"food": 1000, "accommodation": 3000, "local_transport": 600, "intercity_transport": 2400}
    assert {p["name_en"] for p in item["places"]} == {"Lake", "Hill"}
    assert item["plan"]["by_category"] == shown
    row = candidates(postgres_session)[0]
    everything = str({c.name: getattr(row, c.name) for c in row.__table__.columns})
    for private in ("Secret", "Dinner", "Sylhet weekend", g.ledger_id, *map(str, g.uid.values()), *g.pid.values()):
        assert private not in everything


def test_places_are_optional_and_must_belong_to_the_trip(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat, other = P.build(postgres_session), P.build(postgres_session, name_en="Elsewhere")
    wrong, hidden = place(postgres_session, other.destination.id), place(postgres_session, cat.destination.id, "hidden", published=False)
    g = dated_ledger(client, postgres_session, fake)
    L.add(g)
    close(g)
    for bad in (wrong, hidden):
        assert feedback(g, "owner", "OFFER", destination_id=str(cat.destination.id), place_ids=[str(bad.id)]).status_code == 422
    assert not state(g)["offered"]
    for who, action in (("owner", "OFFER"), ("nila", "AGREE"), ("mitu", "AGREE")):
        assert feedback(g, who, action).status_code == 200
    row = candidates(postgres_session)[0]
    assert (row.visited_place_ids, row.destination_id, row.plan_comparison) == ([], None, None)


def test_a_placeholder_or_an_empty_ledger_cannot_be_shared(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    g = dated_ledger(client, postgres_session, fake)
    close(g)
    assert state(g)["blocked"] == "NO_EXPENSES" and feedback(g, "owner", "OFFER").status_code == 409
    assert g.browsers["owner"].post(g.url("/reopen"), json={}).status_code == 200
    L.add(g)
    assert g.browsers["owner"].post(g.url("/participants"), json={"kind": "PLACEHOLDER", "label": "Uncle"}).status_code == 201
    close(g)
    assert state(g)["blocked"] == "PLACEHOLDERS" and feedback(g, "owner", "OFFER").status_code == 409


# ---------------------------------------------------------------- the quick cost form


def test_quick_form_once_per_member_and_trip_dates(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    spot = place(postgres_session, cat.destination.id)
    one = tours.verified(client, postgres_session, fake, "one@example.com", "203.0.113.91")
    two = tours.verified(client, postgres_session, fake, "two@example.com", "203.0.113.92")
    assert client.post(FORM, json=quick(cat.destination.id)).status_code in (401, 403)
    sent = one.post(FORM, json=quick(cat.destination.id, place_ids=[str(spot.id)]))
    assert sent.status_code == 201 and sent.json() == {"received": True}, sent.text
    again = one.post(FORM, json=quick(cat.destination.id, party_size=2))
    assert again.status_code == 409 and again.json()["error"]["code"] == "TRIP_ALREADY_SHARED"
    assert two.post(FORM, json=quick(cat.destination.id)).status_code == 201
    later = (today() - timedelta(days=7)).isoformat()
    assert one.post(FORM, json=quick(cat.destination.id, start_date=later, end_date=later)).status_code == 201

    items = moderator(client, postgres_session, fake).get(QUEUE, params={"origin": "QUICK_FORM"}).json()["items"]
    assert len(items) == 3 and {i["origin"] for i in items} == {"QUICK_FORM"}
    first = items[-1]
    assert (first["total_bdt"], first["days"], first["per_person_day_bdt"]) == (23000, 3, 1917) and first["places"][0]["name_en"] == "Lake"
    owner = str(fake.users["one@example.com"]["id"])
    for row in candidates(postgres_session):
        assert owner not in str({c.name: getattr(row, c.name) for c in row.__table__.columns})
    assert not postgres_session.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.action.like("cost_candidate%")))


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"end_date": (date.today() + timedelta(days=5)).isoformat()}, "end_date"),
        ({"end_date": (date.today() - timedelta(days=30)).isoformat()}, "end_date"),
        ({"start_date": (date.today() - timedelta(days=800)).isoformat()}, "start_date"),
        ({"totals": {"food": 0}}, "totals"),
        ({"totals": {"souvenirs": 10}}, "totals"),
        ({"totals": {"food": 10.5}}, "totals"),
        ({"totals": {"food": -1}}, "totals"),
        ({"party_size": 0}, "party_size"),
        ({"place_ids": [str(uuid.uuid4())]}, "place_ids"),
        ({"destination_id": str(uuid.uuid4())}, "destination_id"),
        ({"note": "call me"}, "note"),
    ],
)
def test_quick_form_refuses_bad_input(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue, change: dict[str, Any], field: str) -> None:
    cat = P.build(postgres_session)
    member = tours.verified(client, postgres_session, fake, "one@example.com", "203.0.113.91")
    refused = member.post(FORM, json=quick(cat.destination.id, **change))
    assert refused.status_code == 422, refused.text
    assert any(field in e["field"] for e in refused.json()["error"]["field_errors"]), refused.text
    assert candidates(postgres_session) == []


def test_quick_form_is_not_a_way_around_the_groups_answer(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    g = dated_ledger(client, postgres_session, fake)
    dates = {k: g.summary()["ledger"][k] for k in ("start_date", "end_date")}
    L.add(g)
    refused = g.browsers["nila"].post(FORM, json=quick(cat.destination.id, **dates))
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "TRIP_HAS_LEDGER"


def test_quick_form_is_rate_limited(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    member = tours.verified(client, postgres_session, fake, "one@example.com", "203.0.113.91")
    codes = []
    for back in range(11):
        day = (today() - timedelta(days=20 + back)).isoformat()
        codes.append(member.post(FORM, json=quick(cat.destination.id, start_date=day, end_date=day)).status_code)
    assert codes == [201] * 10 + [429]


# ---------------------------------------------------------------- staff


def price(cat: P.Catalogue, key: str = "room", **extra: Any) -> dict[str, Any]:
    unit = {"room": {"unit": "per_room", "capacity": 2}, "meals": {"unit": "per_meal"}}[key]
    return {"item_id": str(cat.items[key].id), "tier": "standard", "low": 1400, "expected": 1500, "high": 1600, **unit, **extra}


def submitted(client: TestClient, session: Session, fake: support.FakeGoTrue, cat: P.Catalogue, **overrides: Any) -> str:
    member = tours.verified(client, session, fake, "one@example.com", "203.0.113.91")
    assert member.post(FORM, json=quick(cat.destination.id, **overrides)).status_code == 201
    return str(candidates(session)[0].id)


def actions(session: Session) -> list[str]:
    session.expire_all()
    return [e.action for e in session.scalars(select(AuditEvent).order_by(AuditEvent.occurred_at, AuditEvent.id)) if e.action.startswith(("cost_candidate", "planner_record"))]


def test_only_staff_see_the_queue(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    member = tours.verified(client, postgres_session, fake, "one@example.com", "203.0.113.91")
    assert member.get(QUEUE).status_code == 404
    assert member.post(f"{QUEUE}/{uuid.uuid4()}/dismiss", json={"reason": "not mine"}).status_code == 404


def test_use_makes_a_draft_community_price_and_changes_no_published_price(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    key = submitted(client, postgres_session, fake, cat)
    before = client.post("/api/v1/planner/estimates", json=P.trip(cat)).json()
    published = select(func.count()).select_from(PlannerPriceRecord).where(PlannerPriceRecord.status == "published")
    count = postgres_session.scalar(published)
    staff = moderator(client, postgres_session, fake)
    used = staff.post(f"{QUEUE}/{key}/use", json=price(cat))
    assert used.status_code == 201, used.text
    record = used.json()["record"]
    assert (record["status"], record["source_type"], record["reports"]) == ("draft", "community_report", 1)
    assert "not independently verified" in record["publisher"] and "quick cost form" in record["source_ref"]
    assert used.json()["candidate"]["price_record_ids"] == [record["id"]]
    assert client.post("/api/v1/planner/estimates", json=P.trip(cat)).json()["total"] == before["total"]
    assert postgres_session.scalar(published) == count
    assert actions(postgres_session) == ["planner_record.created", "cost_candidate.used"]
    # #270: a price that travellers reported says so; a news or guide price of the same source type does not.
    row = postgres_session.get(PlannerPriceRecord, uuid.UUID(record["id"]))
    assert row is not None
    assert source_label(SourceType(row.source_type), row.licence)["en"] == "Cost shared by travellers"
    assert staff.get(QUEUE).json()["items"] == [] and len(staff.get(QUEUE, params={"status": "USED"}).json()["items"]) == 1
    assert staff.post(f"{QUEUE}/{key}/use", json=price(cat)).status_code == 422  # the same item and tier again
    assert staff.post(f"{QUEUE}/{key}/dismiss", json={"reason": "changed my mind"}).status_code == 409
    assert staff.post(f"{QUEUE}/{key}/seal", json={"reason": "too late now"}).status_code == 409


def test_a_price_needs_the_same_destination_and_a_category_that_was_paid_for(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat, other = P.build(postgres_session), P.build(postgres_session, name_en="Elsewhere")
    key = submitted(client, postgres_session, fake, cat, totals={"food": 500})
    staff = moderator(client, postgres_session, fake)
    assert staff.post(f"{QUEUE}/{key}/use", json=price(cat)).json()["error"]["field_errors"] == [{"field": "item_id", "code": "NOT_IN_REPORT"}]
    assert staff.post(f"{QUEUE}/{key}/use", json=price(other)).json()["error"]["field_errors"] == [{"field": "item_id", "code": "NOT_FOUND"}]
    assert staff.post(f"{QUEUE}/{key}/use", json=price(cat, status="published")).status_code == 422
    assert candidates(postgres_session)[0].status == "NEW" and actions(postgres_session) == []


def test_dismissing_needs_a_reason_and_is_audited(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    key = submitted(client, postgres_session, fake, cat)
    staff = moderator(client, postgres_session, fake)
    assert staff.post(f"{QUEUE}/{key}/dismiss", json={}).status_code == 422
    assert staff.post(f"{QUEUE}/{key}/dismiss", json={"reason": "Totals look invented"}).status_code == 200
    assert staff.post(f"{QUEUE}/{key}/use", json=price(cat)).status_code == 409
    event = postgres_session.scalar(select(AuditEvent).where(AuditEvent.action == "cost_candidate.dismissed"))
    assert event is not None and event.reason == "Totals look invented"


def test_a_sealed_trip_never_becomes_a_price(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    key = submitted(client, postgres_session, fake, cat)
    staff = moderator(client, postgres_session, fake)
    assert staff.post(f"{QUEUE}/{key}/seal", json={"reason": "Accuracy trip 4"}).json()["sealed"] is True
    assert staff.post(f"{QUEUE}/{key}/use", json=price(cat)).status_code == 409
    assert actions(postgres_session) == ["cost_candidate.sealed"]


def test_an_outlier_is_shown_not_dropped(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    cat = P.build(postgres_session)
    submitted(client, postgres_session, fake, cat, totals={"food": 900_000})
    member = tours.verified(client, postgres_session, fake, "two@example.com", "203.0.113.92")
    assert member.post(FORM, json=quick(cat.destination.id)).status_code == 201
    modest, wild = moderator(client, postgres_session, fake).get(QUEUE).json()["items"]
    assert wild["outlier"] is True and modest["outlier"] is False
    assert wild["expected_per_person_day_bdt"] == modest["expected_per_person_day_bdt"] > 0
