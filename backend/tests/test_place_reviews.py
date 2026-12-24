"""#268: a review may name a place; the place shows only its published reviews and approved media."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
import test_admin as admin
import test_auth as support
import test_media as media_support
import test_rating_exclusion as ratings
import test_reports as reports_support
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditEvent,
    Destination,
    ModerationTask,
    Report,
    Review,
    ReviewMedia,
    ReviewStatus,
    User,
)
from app.places.models import DestinationPlace
from app.storage import get_storage

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
challenge = reports_support.challenge
storage = media_support.storage
moderator = ratings.moderator
pytestmark = pytest.mark.integration
API = "/api/v1"
ADMIN = "/api/v1/admin"

_review, _publish, _member, _destination = ratings._review, ratings._publish, ratings._verified_member, ratings._destination  # noqa: SLF001


@pytest.fixture()
def client(auth_env: None, postgres_session: Session, fake: support.FakeGoTrue, redis_fake: Any, challenge: Any, storage: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    made = reports_support.client.__wrapped__(auth_env, postgres_session, fake, redis_fake, challenge, monkeypatch)
    browser = next(made)
    browser.app.dependency_overrides[get_storage] = lambda: storage
    yield browser
    next(made, None)


def _place(session: Session, destination: Destination, slug: str, *, published: bool = True) -> DestinationPlace:
    row = DestinationPlace(
        destination_id=destination.id, slug=slug, place_type="beach", name_bn="সৈকত", name_en=slug.title(),
        summary_bn="সুন্দর সৈকত", summary_en="A fine beach", latitude=21.4, longitude=92.0, is_published=published,
        source_type="TEAM_RESEARCH", source_ref="https://example.test/beach", publisher="Team", effective_on=date(2026, 12, 1), next_review_on=date(2027, 3, 1), licence="Internal", researcher="Team", reviewer="Team", verified_on=date(2026, 12, 1),
    )
    session.add(row)
    session.commit()
    return row


def _published(session: Session, moderator: User, destination: Destination, place: DestinationPlace | None, *, guest: bool = False, rating: int = 4, title: str = "Fine") -> Review:
    review = _review(session, destination, None if guest else _member(session), rating=rating, title=title)
    if guest:
        review.guest_scope_hash = uuid.uuid4().bytes * 2
    review.place_id = place.id if place else None
    session.commit()
    return _publish(session, review, moderator)


def _photo(session: Session, storage: Any, review: Review, state: str, position: int = 0) -> ReviewMedia:
    key = f"processed/{uuid.uuid4()}.webp"
    item = ReviewMedia(
        review_id=review.id, kind="image", state=state, position=position, content_type="image/webp", size_bytes=10,
        quarantine_key=f"quarantine/{uuid.uuid4()}", processed_key=key, alt_text=f"A {state} photo", ownership_declared=True,
    )
    session.add(item)
    session.commit()
    storage.objects[(media_support.MEDIA_BUCKET, key)] = b"x"
    return item


def _feed(client: TestClient, destination: Destination, **params: Any) -> dict[str, Any]:
    response = client.get(f"{API}/destinations/{destination.id}/reviews", params=params)
    assert response.status_code == 200, response.text
    return dict(response.json())


def test_a_member_tags_changes_and_clears_the_place(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    destination = _destination(postgres_session)
    north, south = _place(postgres_session, destination, "north"), _place(postgres_session, destination, "south")
    nila = admin.staff_client(client, postgres_session, fake, "nila@example.test", None, "203.0.113.60", aal="aal1")
    made = nila.post(f"{API}/reviews/member", json=media_support._review_body(destination, place_id=str(north.id)))  # noqa: SLF001
    assert made.status_code == 201, made.text
    url = f"{API}/reviews/{made.json()['review_id']}"
    assert nila.get(url).json()["place_id"] == str(north.id)
    for version, wanted in ((1, str(south.id)), (2, None)):
        edited = nila.patch(f"{url}/pending", json={"expected_version": version, "place_id": wanted})
        assert edited.status_code == 200, edited.text
        assert nila.get(url).json()["place_id"] == wanted
    # An edit that leaves the place out keeps it.
    assert nila.patch(f"{url}/pending", json={"expected_version": 3, "place_id": str(north.id)}).status_code == 200
    assert nila.patch(f"{url}/pending", json={"expected_version": 4, "title": "A new title"}).status_code == 200
    assert nila.get(url).json()["place_id"] == str(north.id)


def test_a_place_must_be_published_and_in_the_same_destination(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue) -> None:
    destination, other = _destination(postgres_session), _destination(postgres_session, "Elsewhere")
    hidden = _place(postgres_session, destination, "hidden", published=False)
    foreign = _place(postgres_session, other, "foreign")
    good = _place(postgres_session, destination, "good")
    nila = admin.staff_client(client, postgres_session, fake, "nila@example.test", None, "203.0.113.61", aal="aal1")
    bad = (str(hidden.id), str(foreign.id), str(uuid.uuid4()))
    for place_id in bad:
        refused = nila.post(f"{API}/reviews/member", json=media_support._review_body(destination, place_id=place_id))  # noqa: SLF001
        assert refused.status_code == 422 and refused.json()["error"]["field_errors"][0]["field"] == "place_id"
    made = nila.post(f"{API}/reviews/member", json=media_support._review_body(destination, place_id=str(good.id)))  # noqa: SLF001
    url = f"{API}/reviews/{made.json()['review_id']}"
    assert nila.patch(f"{url}/pending", json={"expected_version": 1, "place_id": bad[1]}).status_code == 422
    assert nila.get(url).json()["place_id"] == str(good.id) and nila.get(url).json()["version"] == 1


def test_a_guest_can_name_a_place_too(client: TestClient, postgres_session: Session) -> None:
    destination = _destination(postgres_session)
    place = _place(postgres_session, destination, "north")
    body = media_support._review_body(destination, place_id=str(place.id), guest_scope_secret="s" * 48, guest_display_name="Rahim", turnstile_token="t")  # noqa: SLF001
    made = reports_support._visitor(client, "203.0.113.62").post(f"{API}/reviews/guest", json=body)  # noqa: SLF001
    assert made.status_code == 201, made.text
    review = postgres_session.get(Review, uuid.UUID(made.json()["review_id"]))
    assert review is not None and review.place_id == place.id


def test_the_feed_filters_by_place_and_keeps_reviews_without_one(client: TestClient, postgres_session: Session, moderator: User) -> None:
    destination, other = _destination(postgres_session), _destination(postgres_session, "Elsewhere")
    north, south = _place(postgres_session, destination, "north"), _place(postgres_session, destination, "south")
    foreign = _place(postgres_session, other, "foreign")
    about_north = [_published(postgres_session, moderator, destination, north, title=f"North {n}") for n in range(3)]
    about_south = _published(postgres_session, moderator, destination, south, guest=True, rating=2)
    whole = _published(postgres_session, moderator, destination, None)
    pending = _review(postgres_session, destination, _member(postgres_session))
    pending.place_id = north.id
    postgres_session.commit()

    everything = {item["id"]: item["place"] for item in _feed(client, destination)["items"]}
    assert set(everything) == {str(r.id) for r in (*about_north, about_south, whole)}
    assert everything[str(whole.id)] is None
    assert everything[str(about_south.id)] == {"id": str(south.id), "slug": "south", "name_bn": "সৈকত", "name_en": "South"}

    first = _feed(client, destination, place_id=str(north.id), limit=2)
    rest = _feed(client, destination, place_id=str(north.id), limit=2, after=first["next_cursor"])
    assert [i["id"] for i in first["items"] + rest["items"]] == [str(r.id) for r in reversed(about_north)]
    assert rest["next_cursor"] is None and first["guest_rating_count"] == 0
    only_south = _feed(client, destination, place_id=str(south.id))
    assert (only_south["guest_rating_average"], only_south["guest_rating_count"]) == (2.0, 1)
    for wrong in (foreign.id, uuid.uuid4()):
        assert client.get(f"{API}/destinations/{destination.id}/reviews", params={"place_id": str(wrong)}).status_code == 404

    counts = {i["slug"]: i["review_count"] for i in client.get(f"{API}/destinations/{destination.id}/places").json()["items"]}
    assert counts == {"north": 3, "south": 1}


def test_a_place_that_is_no_longer_shown_leaves_its_reviews_on_the_destination(client: TestClient, postgres_session: Session, moderator: User) -> None:
    destination = _destination(postgres_session)
    place = _place(postgres_session, destination, "north")
    review = _published(postgres_session, moderator, destination, place)
    place.is_published = False
    postgres_session.commit()
    items = _feed(client, destination)["items"]
    assert [i["id"] for i in items] == [str(review.id)] and items[0]["place"] is None
    postgres_session.delete(place)
    postgres_session.commit()
    postgres_session.expire_all()
    kept = postgres_session.get(Review, review.id)
    assert kept is not None and kept.place_id is None and len(_feed(client, destination)["items"]) == 1


def test_only_approved_media_of_published_reviews_is_ever_shown(client: TestClient, postgres_session: Session, moderator: User, storage: Any) -> None:
    destination = _destination(postgres_session)
    north, south = _place(postgres_session, destination, "north"), _place(postgres_session, destination, "south")
    shown_review = _published(postgres_session, moderator, destination, north)
    approved = _photo(postgres_session, storage, shown_review, "approved")
    for state in ("pending", "rejected", "removed", "awaiting_upload"):
        _photo(postgres_session, storage, shown_review, state)
    waiting = _review(postgres_session, destination, _member(postgres_session))
    waiting.place_id = north.id
    postgres_session.commit()
    _photo(postgres_session, storage, waiting, "approved")
    hidden = _published(postgres_session, moderator, destination, north)
    _photo(postgres_session, storage, hidden, "approved")
    hidden.status = ReviewStatus.HIDDEN
    postgres_session.commit()
    _photo(postgres_session, storage, _published(postgres_session, moderator, destination, south), "approved")

    url = f"{API}/destinations/{destination.id}/places/north"
    page = client.get(f"{url}/media").json()
    assert [i["id"] for i in page["items"]] == [str(approved.id)] and page["next_cursor"] is None
    assert page["items"][0]["alt_text"] == "A approved photo" and page["items"][0]["review_id"] == str(shown_review.id)
    assert client.get(f"{url}/review-summary").json()["media_count"] == 1
    feed_media = [m["id"] for i in _feed(client, destination, place_id=str(north.id))["items"] for m in i["media"]]
    assert feed_media == [str(approved.id)]


def test_place_media_pages_newest_first_without_gaps(client: TestClient, postgres_session: Session, moderator: User, storage: Any) -> None:
    destination = _destination(postgres_session)
    place = _place(postgres_session, destination, "north")
    groups: list[tuple[datetime, uuid.UUID, list[str]]] = []
    for n in range(4):
        review = _published(postgres_session, moderator, destination, place)
        review.published_at = datetime(2026, 12, 1, tzinfo=UTC) + timedelta(days=n // 2)  # two reviews share each moment
        postgres_session.commit()
        photos = {p: str(_photo(postgres_session, storage, review, "approved", p).id) for p in (2, 0, 1)}
        groups.append((review.published_at, review.id, [photos[p] for p in range(3)]))  # the author's order
    expected = [m for _, _, media in sorted(groups, key=lambda g: g[:2], reverse=True) for m in media]
    seen: list[str] = []
    after: str | None = None
    while True:
        page = client.get(f"{API}/destinations/{destination.id}/places/north/media", params={"limit": 2} | ({"after": after} if after else {})).json()
        seen += [i["id"] for i in page["items"]]
        after = page["next_cursor"]
        if not after:
            break
    assert seen == expected
    assert client.get(f"{API}/destinations/{destination.id}/places/north/media", params={"after": "nonsense"}).status_code == 422
    assert client.get(f"{API}/destinations/{destination.id}/places/nowhere/media").status_code == 404
    assert client.get(f"{API}/destinations/{uuid.uuid4()}/places/north/review-summary").status_code == 404


def test_a_place_keeps_the_two_ratings_apart_and_hides_a_score_below_five(client: TestClient, postgres_session: Session, moderator: User) -> None:
    destination = _destination(postgres_session)
    place = _place(postgres_session, destination, "north")
    for _ in range(4):
        _published(postgres_session, moderator, destination, place, rating=5)
    for _ in range(6):
        _published(postgres_session, moderator, destination, place, guest=True, rating=1)
    url = f"{API}/destinations/{destination.id}/places/north/review-summary"
    before = client.get(url).json()
    assert before["review_count"] == 10
    assert before["community_rating"] == {"average": None, "score": None, "count": 4}, "guests never fill the member count"
    assert before["guest_feedback"] == {"average": 1.0, "score": None, "count": 6}
    _published(postgres_session, moderator, destination, place, rating=5)
    after = client.get(url).json()
    assert after["community_rating"] == {"average": 5.0, "score": pytest.approx(4.25), "count": 5}
    assert after["guest_feedback"]["average"] == 1.0
    # A member review from someone who is not verified is public but does not count.
    unverified = _review(postgres_session, destination, ratings._user(postgres_session), rating=1)  # noqa: SLF001
    unverified.place_id = place.id
    postgres_session.commit()
    _publish(postgres_session, unverified, moderator)
    final = client.get(url).json()
    assert (final["review_count"], final["community_rating"]["count"]) == (12, 5)


def test_a_photo_is_reported_through_the_review_report(client: TestClient, postgres_session: Session, fake: support.FakeGoTrue, moderator: User, storage: Any) -> None:
    destination = _destination(postgres_session)
    place = _place(postgres_session, destination, "north")
    review = _published(postgres_session, moderator, destination, place)
    photo = _photo(postgres_session, storage, review, "approved")
    waiting = _photo(postgres_session, storage, review, "pending")
    foreign = _photo(postgres_session, storage, _published(postgres_session, moderator, destination, place), "approved")
    reader = admin.staff_client(client, postgres_session, fake, "reader@example.test", None, "203.0.113.64", aal="aal1")
    for wrong in (waiting.id, foreign.id, uuid.uuid4()):
        assert reader.post(f"{API}/reviews/{review.id}/reports", json={"reason_code": "privacy", "media_id": str(wrong)}).status_code == 404
    made = reader.post(f"{API}/reviews/{review.id}/reports", json={"reason_code": "privacy", "media_id": str(photo.id)})
    assert made.status_code == 201, made.text

    visitor = reports_support._visitor(client, "203.0.113.65")  # noqa: SLF001
    body = {"review_id": str(review.id), "reason_code": "copyright", "turnstile_token": "t"}
    assert visitor.post(f"{API}/public/review-reports", json=body | {"media_id": str(waiting.id)}).json() == {"received": True}
    assert visitor.post(f"{API}/public/review-reports", json=body | {"media_id": str(photo.id)}).json() == {"received": True}
    rows = postgres_session.scalars(select(Report).order_by(Report.created_at)).all()
    assert [(r.source, r.media_id) for r in rows] == [("member", photo.id), ("anonymous", photo.id)], "a pending photo is not disclosed or reported"

    mod = admin.staff_client(client, postgres_session, fake, "mod@example.test", "moderator", "203.0.113.66")
    subject = next(i["subject"] for i in mod.get(f"{ADMIN}/queue").json()["items"] if i["subject"].get("report_id") == made.json()["report_id"])
    assert subject["media"]["id"] == str(photo.id) and subject["place"]["name_en"] == "North"
    assert mod.post(f"{ADMIN}/submissions/{review.id}/media/{photo.id}/url").status_code == 200
    event = postgres_session.scalar(select(AuditEvent).where(AuditEvent.action == "report.create"))
    assert event is not None and event.event_metadata["media_id"] == str(photo.id)
    assert postgres_session.scalar(select(ModerationTask).where(ModerationTask.subject_id == rows[0].id)) is not None
