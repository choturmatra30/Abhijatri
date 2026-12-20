"""Live places from Google (API.md 5.24.7): ranking, the request sent, the daily cap and clean failures.

Google is never called: the HTTP layer is a fake transport. Test IDs PLN-LIVE-01 to PLN-LIVE-11.
"""

from __future__ import annotations

import json
import logging
import uuid
from functools import partial
from typing import Any

import httpx
import planner_support as P
import pytest
import test_auth as support
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DestinationStatus
from app.planner import places

auth_env = support.auth_env
fake = support.fake
redis_fake = support.redis_fake
client = support.client
_reset_limiter = support._reset_limiter  # noqa: SLF001

TEST_KEY = "-".join(["places", "key", "for", "tests"])
QUERY = places.Query("Cox's Bazar", "hotel", "en", 21.4272, 92.0058)


@pytest.fixture()
def keyed(monkeypatch: pytest.MonkeyPatch, auth_env: None) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", TEST_KEY)
    get_settings.cache_clear()


def raw(name: str, rating: float | None, count: int | None, **extra: Any) -> dict[str, Any]:
    place: dict[str, Any] = {
        "id": f"id-{name}", "displayName": {"text": name, "languageCode": "en"}, "businessStatus": "OPERATIONAL",
        "googleMapsUri": f"https://maps.google.com/?cid={len(name)}", "rating": rating, "userRatingCount": count,
    }
    place.update(extra)
    return {k: v for k, v in place.items() if v is not None}


def transport(answer: Any, status: int = 200, seen: list[httpx.Request] | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=answer)

    return httpx.MockTransport(handler)


def use(client: TestClient, fake_transport: httpx.BaseTransport) -> None:
    search = partial(places.search, transport=fake_transport)
    client.app.dependency_overrides[places.get_places_search] = lambda: search  # type: ignore[attr-defined]


def url(destination_id: uuid.UUID) -> str:
    return f"/api/v1/planner/destinations/{destination_id}/live-places"


# PLN-LIVE-01
def test_many_good_ratings_beat_a_few_perfect_ones() -> None:
    # (4.6*2000 + 200)/2050 = 4.585; (4.4*300 + 200)/350 = 4.343; (5.0*2 + 200)/52 = 4.038
    out = places.ranked([raw("Two fans", 5.0, 2), raw("Solid", 4.4, 300), raw("Favourite", 4.6, 2000)])
    assert [(p.rank, p.name, p.rating) for p in out] == [(1, "Favourite", 4.6), (2, "Solid", 4.4), (3, "Two fans", 5.0)]


# PLN-LIVE-02
def test_closed_unrated_and_malformed_places_are_left_out() -> None:
    out = places.ranked([
        raw("Closed", 4.9, 900, businessStatus="CLOSED_PERMANENTLY"),
        raw("Unrated", None, None),
        raw("Bad link", 4.9, 900, googleMapsUri="javascript:alert(1)"),
        {"id": 7},
        raw("Good", 4.0, 10),
    ])
    assert [p.name for p in out] == ["Good"]


# PLN-LIVE-03
def test_prices_and_credits_are_read() -> None:
    place = places.ranked([raw(
        "Inn", 4.2, 80, priceLevel="PRICE_LEVEL_MODERATE", primaryTypeDisplayName={"text": "Hotel"},
        priceRange={"startPrice": {"currencyCode": "BDT", "units": "500"}, "endPrice": {"currencyCode": "BDT", "units": "1000"}},
        attributions=[{"provider": "A guide", "providerUri": "https://guide.example"}, {"provider": "B", "providerUri": "ftp://b"}],
    )])[0]
    assert place.price_level == "moderate" and place.type_label == "Hotel"
    assert place.price_range is not None and place.price_range.model_dump() == {"currency": "BDT", "low": 500, "high": 1000}
    assert [c.model_dump() for c in place.attributions] == [
        {"provider": "A guide", "uri": "https://guide.example"}, {"provider": "B", "uri": None},
    ]
    assert len(places.ranked([raw(f"p{n}", 4.0, 10) for n in range(20)])) == places.MAX_RESULTS


# PLN-LIVE-04
def test_the_request_has_the_key_in_a_header_and_no_user_data(keyed: None) -> None:
    seen: list[httpx.Request] = []
    assert places.search(QUERY, transport=transport({}, seen=seen)) == []  # no match is an empty object
    request = seen[0]
    assert str(request.url) == places.SEARCH_URL and TEST_KEY not in str(request.url)
    assert request.headers["x-goog-api-key"] == TEST_KEY
    assert set(request.headers["x-goog-fieldmask"].split(",")) == {f"places.{f}" for f in places.FIELDS}
    assert json.loads(request.content) == {
        "textQuery": "hotels and resorts in Cox's Bazar, Bangladesh", "includedType": "lodging", "languageCode": "en",
        "regionCode": "BD", "pageSize": 20,
        "locationBias": {"circle": {"center": {"latitude": 21.4272, "longitude": 92.0058}, "radius": 30000.0}},
    }


# PLN-LIVE-05
@pytest.mark.parametrize(("answer", "status"), [({"error": {"message": "secret detail"}}, 403), ([], 200), ({"places": "x"}, 200)])
def test_bad_answers_raise_without_google_text(keyed: None, answer: Any, status: int) -> None:
    with pytest.raises(places.PlacesError) as error:
        places.search(QUERY, transport=transport(answer, status))
    assert "secret" not in str(error.value) and TEST_KEY not in str(error.value)


# PLN-LIVE-06
@pytest.mark.integration
def test_live_places_over_http(keyed: None, client: TestClient, postgres_session: Session) -> None:
    cat = P.build(postgres_session)
    use(client, transport({"places": [raw("Second", 4.1, 50), raw("First", 4.7, 900)]}))
    response = client.get(url(cat.destination.id), params={"kind": "hotel", "lang": "en"})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert [p["name"] for p in body["items"]] == ["First", "Second"]
    assert body["attribution"] == "Google Maps" and body["note"]["bn"] and body["note"]["en"]
    assert TEST_KEY not in response.text


# PLN-LIVE-07
@pytest.mark.integration
def test_without_a_key_google_is_not_called(client: TestClient, postgres_session: Session) -> None:
    cat = P.build(postgres_session)
    seen: list[httpx.Request] = []
    use(client, transport({}, seen=seen))
    response = client.get(url(cat.destination.id), params={"kind": "hotel"})
    assert response.status_code == 503 and response.json()["error"]["code"] == "LIVE_PLACES_UNAVAILABLE"
    assert seen == []


# PLN-LIVE-08
@pytest.mark.integration
def test_the_daily_limit_stops_calls(
    keyed: None, client: TestClient, postgres_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_DAILY_LIMIT", "2")
    get_settings.cache_clear()
    cat = P.build(postgres_session)
    seen: list[httpx.Request] = []
    use(client, transport({"places": []}, seen=seen))
    answers = [client.get(url(cat.destination.id), params={"kind": k}) for k in ("hotel", "restaurant", "attraction")]
    assert [a.status_code for a in answers] == [200, 200, 503]
    assert len(seen) == 2 and int(answers[2].headers["retry-after"]) > 0


# PLN-LIVE-09
@pytest.mark.integration
def test_a_google_failure_is_a_clean_503(
    keyed: None, client: TestClient, postgres_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    cat = P.build(postgres_session)
    use(client, transport({"error": {"message": "billing disabled"}}, 403))
    with caplog.at_level(logging.INFO):
        response = client.get(url(cat.destination.id), params={"kind": "hotel"})
    assert response.status_code == 503 and "billing" not in response.text
    assert "live places failed: HTTP 403" in caplog.text and TEST_KEY not in caplog.text


# PLN-LIVE-10
@pytest.mark.integration
def test_unknown_drafts_and_bad_kinds_are_refused_before_any_call(
    keyed: None, client: TestClient, postgres_session: Session
) -> None:
    draft = P.build(postgres_session, name_en="Draftpur", status=DestinationStatus.DRAFT)
    seen: list[httpx.Request] = []
    use(client, transport({}, seen=seen))
    assert client.get(url(draft.destination.id), params={"kind": "hotel"}).status_code == 404
    assert client.get(url(uuid.uuid4()), params={"kind": "hotel"}).status_code == 404
    assert client.get(url(draft.destination.id), params={"kind": "casino"}).status_code == 422
    assert seen == []


# PLN-LIVE-11
@pytest.mark.integration
def test_live_places_never_change_an_estimate(keyed: None, client: TestClient, postgres_session: Session) -> None:
    cat = P.build(postgres_session)
    before = client.post("/api/v1/planner/estimates", json=P.trip(cat)).json()
    use(client, transport({"places": [raw("Palace", 4.9, 5000, priceLevel="PRICE_LEVEL_VERY_EXPENSIVE")]}))
    assert client.get(url(cat.destination.id), params={"kind": "hotel"}).status_code == 200
    assert client.post("/api/v1/planner/estimates", json=P.trip(cat)).json() == before
