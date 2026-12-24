"""#266: places inside a destination with their stays, food and activities, and "Report wrong info"."""

import copy
import json
import sys
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import test_admin as admin
import test_auth as support
import test_reports as reports_support
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuditEvent, Destination, DestinationStatus, ModerationTask
from app.offline import packs
from app.places import reports as place_reports
from app.places import service
from app.places.models import DestinationPlace, PlaceInfoReport, PlaceListing

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import place_seed_content as content  # noqa: E402
import place_seed_rules as rules  # noqa: E402
import seed_destinations  # noqa: E402

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
challenge = reports_support.challenge
client = reports_support.client
configure = reports_support.configure
integration = pytest.mark.integration
API = "/api/v1"
TODAY = content.CHECKED


def _seed(session: Session) -> dict[str, uuid.UUID]:
    report = seed_destinations.seed(session)
    session.commit()
    return {key: uuid.UUID(str(row["destination_id"])) for key, row in report.items()}


def _place(session: Session, slug: str) -> DestinationPlace:
    row = session.scalar(select(DestinationPlace).where(DestinationPlace.slug == slug))
    assert row is not None
    return row


def _listing(session: Session, name: str) -> PlaceListing:
    row = session.scalar(select(PlaceListing).where(PlaceListing.name_en == name))
    assert row is not None
    return row


# ---- the content file ----


def test_the_content_file_passes_its_own_rules() -> None:
    assert rules.check(content.PLACES, content.CHECKED, TODAY) == []


@pytest.mark.parametrize("key", ["coxs-bazar", "sylhet"])
def test_two_destinations_have_enough_places_stays_and_restaurants(key: str) -> None:
    places = content.PLACES[key]
    assert len(places) >= 6 and all(place.get("photo") for place in places)
    listings = [listing for place in places for listing in place["listings"]]
    bands = {item["price_band"] for item in listings if item["kind"] == "stay"}
    assert len(bands) >= 2
    assert sum(item["kind"] == "eat" for item in listings) >= 3
    assert any(item["kind"] == "do" and item.get("price") for item in listings)


def test_an_activity_that_is_stopped_is_not_offered() -> None:
    assert "parasail" not in json.dumps(content.PLACES, default=str).lower(), "the destination guide says parasailing is stopped"


def _broken(change: Any) -> list[str]:
    places = copy.deepcopy(content.PLACES)
    change(places["coxs-bazar"][0])
    return rules.check(places, content.CHECKED, TODAY)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda p: p.pop("source_ref"), "source_ref is missing"),
        (lambda p: p.update(licence=""), "licence is missing"),
        (lambda p: p.update(verified_on=None), "no checked date"),
        (lambda p: p.update(verified_on=TODAY + timedelta(days=1)), "in the future"),
        (lambda p: p["photo"].update(licence="All rights reserved"), "photo licence"),
        (lambda p: p["photo"].update(credit=" "), "photo has no credit"),
        (lambda p: p.update(latitude="91.970533", longitude="21.428066"), "map point"),
        (lambda p: p["listings"][0].update(source_ref="https://www.booking.com/hotel/bd/x.html"), "not an allowed source"),
        (lambda p: p["listings"][0].update(source_ref="https://maps.google.com/?q=x"), "not an allowed source"),
        (lambda p: p["listings"][0].update(rating=4.5), "rating is never stored"),
        (lambda p: p["listings"][0].update(price=None), "sourced price"),
        (lambda p: p["listings"][0].update(price_band="premium"), "does not fit the premium band"),
        (lambda p: p["listings"][0]["price"].update(source_ref=""), "https address"),
        (lambda p: p["listings"][1].update(key=p["listings"][0]["key"]), "used twice"),
    ],
)
def test_the_loader_refuses_a_record_without_source_date_or_licence(change: Any, expected: str) -> None:
    assert any(expected in problem for problem in _broken(change)), _broken(change)


@integration
def test_a_bad_record_stops_the_seed_before_anything_is_written(postgres_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    places = copy.deepcopy(content.PLACES)
    places["sylhet"][0].pop("licence")
    monkeypatch.setattr(content, "PLACES", places)
    with pytest.raises(SystemExit, match="licence is missing"):
        seed_destinations.seed(postgres_session)
    assert postgres_session.scalar(select(func.count()).select_from(Destination)) == 0


@integration
def test_seeding_twice_changes_nothing_and_a_removed_record_is_unpublished(postgres_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = _seed(postgres_session)
    before = {row.id: row.updated_at for row in postgres_session.scalars(select(PlaceListing))}
    again = seed_destinations.seed(postgres_session)
    postgres_session.commit()
    assert not [name for row in again.values() for name in row if name.startswith(("places_", "listings_"))]
    postgres_session.expire_all()
    assert before == {row.id: row.updated_at for row in postgres_session.scalars(select(PlaceListing))}

    places = copy.deepcopy(content.PLACES)
    gone = places["sylhet"].pop(0)
    monkeypatch.setattr(content, "PLACES", places)
    report = seed_destinations.seed(postgres_session)
    postgres_session.commit()
    assert report["sylhet"]["places_unpublished"] == 1 and report["sylhet"]["listings_unpublished"] == len(gone["listings"])
    assert _place(postgres_session, gone["key"]).is_published is False, "kept, because reviews and reports point at it"
    assert gone["key"] not in {item.slug for item in service.list_places(postgres_session, ids["sylhet"]).items}


# ---- the database ----


@integration
def test_a_listing_must_be_in_the_destination_of_its_place(postgres_session: Session) -> None:
    ids = _seed(postgres_session)
    listing = _listing(postgres_session, "Hotel Shaibal (Parjatan)")
    listing.destination_id = ids["sylhet"]
    with pytest.raises(IntegrityError, match="fk_listings_place_same_destination"):
        postgres_session.commit()
    postgres_session.rollback()


# ---- the public API ----


@integration
def test_the_list_has_counts_and_no_listings_and_the_detail_has_the_tabs(client: TestClient, postgres_session: Session) -> None:
    ids = _seed(postgres_session)
    answer = client.get(f"{API}/destinations/{ids['coxs-bazar']}/places")
    assert answer.status_code == 200 and "max-age" in answer.headers["Cache-Control"]
    body = answer.json()
    assert [item["slug"] for item in body["items"]][:2] == ["laboni-beach", "sugandha-beach"]
    card = body["items"][0]
    assert (card["stay_count"], card["eat_count"], card["do_count"]) == (3, 2, 1) and "stays" not in card
    assert card["photo"]["licence"] and card["provenance"]["verified_on"] and card["refresh_due_on"]
    cached = client.get(f"{API}/destinations/{ids['coxs-bazar']}/places", headers={"If-None-Match": answer.headers["ETag"]})
    assert cached.status_code == 304

    detail = client.get(f"{API}/destinations/{ids['coxs-bazar']}/places/laboni-beach").json()
    by_id = client.get(f"{API}/destinations/{ids['coxs-bazar']}/places/{detail['id']}").json()
    assert detail == by_id and detail["destination_name_en"] == "Cox's Bazar"
    hotel = next(item for item in detail["stays"] if item["name_en"].startswith("Hotel Shaibal"))
    assert hotel["price"] | {} and (hotel["price"]["min_bdt"], hotel["price_band"], hotel["price"]["is_estimate"]) == (4200, "mid", False)
    assert 0 < hotel["distance_km"] < 2 and hotel["provenance"]["source_ref"].startswith("https://hotels.gov.bd/")
    assert not {"rating", "stars", "score"} & set(hotel)
    himchari = client.get(f"{API}/destinations/{ids['coxs-bazar']}/places/himchari").json()
    assert himchari["visit_info"]["is_estimate"] is True and himchari["visit_info"]["fee_max_bdt"] == 100


@integration
def test_unpublished_rows_and_wrong_destinations_are_not_found(client: TestClient, postgres_session: Session) -> None:
    ids = _seed(postgres_session)
    base = f"{API}/destinations/{ids['coxs-bazar']}/places"
    assert client.get(f"{base}/ratargul").status_code == 404
    assert client.get(f"{base}/nope").status_code == 404
    assert client.get(f"{base}/{uuid.uuid4()}").status_code == 404
    _listing(postgres_session, "Hotel Shaibal (Parjatan)").is_published = False
    _place(postgres_session, "himchari").is_published = False
    postgres_session.commit()
    assert client.get(f"{base}/himchari").status_code == 404
    assert "Hotel Shaibal (Parjatan)" not in client.get(f"{base}/laboni-beach").text
    destination = postgres_session.get(Destination, ids["coxs-bazar"])
    assert destination is not None
    destination.status = DestinationStatus.DRAFT
    postgres_session.commit()
    assert client.get(base).status_code == 404 and client.get(f"{base}/laboni-beach").status_code == 404


def test_the_refresh_day_is_the_next_review_or_the_shared_interval() -> None:
    assert service.refresh_due(TODAY) == TODAY + timedelta(days=get_settings().place_refresh_days)
    assert service.refresh_due(TODAY, TODAY + timedelta(days=5)) == TODAY + timedelta(days=5)


@integration
def test_the_offline_pack_carries_the_places(postgres_session: Session) -> None:
    ids = _seed(postgres_session)
    body = json.loads(packs.ensure_current_pack(postgres_session, ids["coxs-bazar"]).row.body)
    assert body["schema_version"] == 1 and len(body["places"]) == 6
    laboni = body["places"][0]
    assert laboni["slug"] == "laboni-beach" and len(laboni["listings"]) == 6 and laboni["refresh_due_on"]
    assert "being_checked" not in json.dumps(body["places"]), "a staff check is live state"
    other = json.loads(packs.ensure_current_pack(postgres_session, ids["bandarban"]).row.body)
    assert other["places"] == []


# ---- report wrong info ----


@integration
def test_a_member_reports_a_listing_and_staff_resolve_it(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    ids = _seed(postgres_session)
    hotel = _listing(postgres_session, "Hotel Shaibal (Parjatan)")
    before = (hotel.price_min_bdt, hotel.phone, hotel.updated_at)
    member = reports_support._member(client, postgres_session, fake, "traveller", 40)  # noqa: SLF001
    url = f"{API}/place-info-reports/listing/{hotel.id}"
    made = member.post(url, json={"reason_code": "wrong_price", "note": "They asked 5000"})
    assert made.status_code == 201, made.text
    assert member.post(url, json={"reason_code": "closed"}).json()["error"]["code"] == "DUPLICATE_OPEN_REPORT"
    assert member.post(url, json={"reason_code": "bad"}).status_code == 422
    assert member.post(f"{API}/place-info-reports/place/{hotel.id}", json={"reason_code": "closed"}).status_code == 404

    page = f"{API}/destinations/{ids['coxs-bazar']}/places/laboni-beach"
    shown = lambda: next(i for i in client.get(page).json()["stays"] if i["id"] == str(hotel.id))  # noqa: E731
    assert shown()["being_checked"] is False, "a report alone changes nothing"

    staff = admin.staff_client(client, postgres_session, fake, "mod@example.test", "moderator", "203.0.113.41")
    queue = staff.get(f"{admin.BASE}/queue", params={"task_type": "place_report"}).json()["items"]
    assert len(queue) == 1
    subject = queue[0]["subject"]
    assert subject["target_name_en"] == "Hotel Shaibal (Parjatan)" and subject["place"]["slug"] == "laboni-beach"
    assert subject["note"] == "They asked 5000" and subject["current"]["price_min_bdt"] == 4200
    task = postgres_session.scalar(select(ModerationTask).where(ModerationTask.task_type == "place_report"))
    assert task is not None
    lease = admin._claim(staff, task)["lease_token"]  # noqa: SLF001
    act = f"{admin.BASE}/place-reports/{subject['report_id']}/transition"
    body = {"to": "being_checked", "expected_version": 1, "reason_code": "checking", "task_id": str(task.id), "lease_token": lease}
    assert staff.post(act, json=body | {"lease_token": str(uuid.uuid4())}).status_code == 409
    assert staff.post(act, json=body | {"reason_code": "made-up"}).status_code == 422
    checking = staff.post(act, json=body)
    assert checking.status_code == 200, checking.text
    assert shown()["being_checked"] is True
    assert staff.post(act, json=body | {"to": "resolved"}).json()["error"]["code"] == "REVIEW_VERSION_CONFLICT"
    done = staff.post(act, json=body | {"to": "resolved", "expected_version": 2, "reason_code": "info-corrected", "note": "Checked the tariff"})
    assert done.status_code == 200 and shown()["being_checked"] is False
    postgres_session.expire_all()
    assert (hotel.price_min_bdt, hotel.phone, hotel.updated_at) == before, "a report never edits the record"
    assert postgres_session.scalar(select(ModerationTask.completed_at).where(ModerationTask.id == task.id)) is not None
    actions = set(postgres_session.scalars(select(AuditEvent.action).where(AuditEvent.target_type == "place_report")))
    assert {"place_report.create", "place_report.being_checked", "place_report.resolved"} <= actions
    assert member.post(url, json={"reason_code": "closed"}).status_code == 201, "a new report is possible after the first is closed"


@integration
def test_a_guest_report_is_challenged_and_never_reveals_anything(client: TestClient, postgres_session: Session, challenge: Any) -> None:
    _seed(postgres_session)
    place = _place(postgres_session, "himchari")
    visitor = reports_support._visitor(client, "203.0.113.50")  # noqa: SLF001
    body = {"target_type": "place", "target_id": str(place.id), "reason_code": "wrong_location", "note": "Gate moved", "turnstile_token": "t"}
    url = f"{API}/public/place-info-reports"
    for sent in (body, body, body | {"target_id": str(uuid.uuid4())}):
        answer = visitor.post(url, json=sent)
        assert (answer.status_code, answer.json()) == (202, {"received": True})
    rows = postgres_session.scalars(select(PlaceInfoReport)).all()
    assert len(rows) == 1 and rows[0].reporter_user_id is None and rows[0].reporter_scope_hash is not None
    assert len(challenge.calls) == 3
    challenge.fail = True
    assert visitor.post(url, json=body).status_code >= 400
    outside = TestClient(client.app, base_url="https://localhost", headers={"Origin": "https://evil.example", "X-Forwarded-For": "203.0.113.51"})
    assert outside.post(url, json=body).status_code == 403


@integration
def test_member_reports_need_a_session(client: TestClient, postgres_session: Session) -> None:
    _seed(postgres_session)
    place = _place(postgres_session, "himchari")
    visitor = reports_support._visitor(client, "203.0.113.52")  # noqa: SLF001
    assert visitor.post(f"{API}/place-info-reports/place/{place.id}", json={"reason_code": "closed"}).status_code in (401, 403)


def test_every_report_reason_has_a_label() -> None:
    from app.places.models import REPORT_REASONS

    assert set(place_reports.LABELS) == set(REPORT_REASONS)
