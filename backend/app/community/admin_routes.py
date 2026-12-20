"""Community routes for staff, under ``/api/v1/admin/community`` (Community-Backend 5.5).

The staff gate is the one every staff route uses: people without a staff role get a 404, the wrong role a 403 that is
audited. Content decisions need the lease of the claimed task, like every other staff decision. Opening a community,
choosing its moderators, moving ownership and archiving are for superadmins who signed in recently.
"""

import uuid
from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.admin import idempotency
from app.admin.routes import (
    DbSession,
    IdempotencyHeader,
    Staff,
    StorageDep,
    Superadmin,
    _no_store,
    _request_id,
    _run,
)
from app.auth.sessions import Principal, require_recent_auth
from app.community import communities, media, moderation, policy, promotions
from app.community import schemas as S
from app.community.policy import actor_for
from app.errors import ApiError

router = APIRouter(prefix="/api/v1/admin/community", tags=["admin-community"], dependencies=[Depends(policy.require_enabled), Depends(_no_store)])

After = Annotated[str | None, Query(max_length=600)]
Limit = Annotated[int, Query(ge=1, le=50)]


def _write(
    session: Session, principal: Principal, request: Request, response: Response, key: str | None, *, action: str, target_type: str, target: Any, body: Any,
    work: Callable[[], dict[str, Any]], status: int = 200,
) -> dict[str, Any]:
    """One audited unit of work; the same Idempotency-Key with the same body returns the first answer."""

    def once() -> tuple[int, dict[str, Any]]:
        return idempotency.run(
            session, actor_id=principal.user.id, operation=f"{action}:{target}"[:120], key=key, payload=body.model_dump(mode="json"), action=lambda: (status, work())
        )

    code, result = _run(session, principal, request, action, target_type, target, once)
    response.status_code = code
    return result


# ---- queue ----


@router.get("/queue")
def staff_queue(
    principal: Staff, session: DbSession, reason: Literal["PRE_MODERATION", "REPORTED", "AUTO_HIDDEN"] | None = None, after: After = None, limit: Limit = 20
) -> dict[str, Any]:
    return moderation.staff_queue(session, actor_for(session, principal), reason=reason, after=after, limit=limit)


@router.get("/posts/{post_id}/media/{media_id}")
def staff_media(post_id: uuid.UUID, media_id: uuid.UUID, principal: Staff, session: DbSession, storage: StorageDep) -> dict[str, Any]:
    """A ten-minute link to a checked photo, so staff can look before they decide."""
    return media.signed_read(session, storage, post_id, media_id, states=("pending", "approved", "rejected"))


# ---- communities ----


@router.get("/communities")
def staff_communities(
    principal: Staff, session: DbSession,
    kind: Literal["DESTINATION", "TOPIC", "PRIVATE"] | None = None,
    status: Literal["ACTIVE", "ARCHIVED"] | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    after: After = None, limit: Limit = 20,
) -> dict[str, Any]:
    return communities.staff_listing(session, actor_for(session, principal), kind=kind, status=status, q=q, after=after, limit=limit)


@router.post("/communities", status_code=201)
def open_community(
    body: S.OpenCommunityCreate, request: Request, response: Response, principal: Superadmin, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    require_recent_auth(principal)
    return _write(
        session, principal, request, response, idempotency_key, action="community.create", target_type="community", target="new", body=body, status=201,
        work=lambda: communities.create_open(session, actor_for(session, principal), body, _request_id(request)),
    )


@router.put("/communities/{community_id}/moderators")
def staff_moderators(
    community_id: uuid.UUID, body: S.ModeratorsIn, request: Request, response: Response, principal: Superadmin, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    require_recent_auth(principal)

    def work() -> dict[str, Any]:
        actor = actor_for(session, principal)
        access = communities.load_managed(session, actor, community_id=community_id, via_staff=True)
        if access.is_private:  # its owner chooses them; staff can move ownership instead
            raise ApiError("INVALID_TRANSITION")
        return communities.set_moderators(session, actor, access, body, _request_id(request))

    return _write(session, principal, request, response, idempotency_key, action="community.moderators", target_type="community", target=community_id, body=body, work=work)


@router.post("/communities/{community_id}/owner-transfer")
def staff_transfer(
    community_id: uuid.UUID, body: S.TransferIn, request: Request, response: Response, principal: Superadmin, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    require_recent_auth(principal)

    def work() -> dict[str, Any]:
        actor = actor_for(session, principal)
        return communities.transfer(session, actor, communities.load_managed(session, actor, community_id=community_id, via_staff=True), body, _request_id(request))

    return _write(session, principal, request, response, idempotency_key, action="community.transfer", target_type="community", target=community_id, body=body, work=work)


@router.post("/communities/{community_id}/archive")
def staff_archive(
    community_id: uuid.UUID, body: S.ArchiveIn, request: Request, response: Response, principal: Superadmin, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    require_recent_auth(principal)

    def work() -> dict[str, Any]:
        actor = actor_for(session, principal)
        return communities.archive(session, actor, communities.load_managed(session, actor, community_id=community_id, via_staff=True), body, request_id=_request_id(request))

    return _write(session, principal, request, response, idempotency_key, action="community.archive", target_type="community", target=community_id, body=body, work=work)


# ---- promotions ----


@router.get("/promotions")
def list_promotions(
    principal: Staff, session: DbSession, status: Literal["OPEN", "ACCEPTED", "DECLINED"] | None = None, after: After = None, limit: Limit = 20
) -> dict[str, Any]:
    return promotions.listing(session, status=status, after=after, limit=limit)


@router.post("/posts/{post_id}/promotions", status_code=201)
def create_promotion(
    post_id: uuid.UUID, body: S.PromotionCreate, request: Request, response: Response, principal: Staff, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    return _write(
        session, principal, request, response, idempotency_key, action="community.promote", target_type="community_post", target=post_id, body=body, status=201,
        work=lambda: promotions.create(session, actor_for(session, principal), post_id, body, _request_id(request)),
    )


@router.post("/promotions/{promotion_id}/decisions")
def decide_promotion(
    promotion_id: uuid.UUID, body: S.PromotionDecisionIn, request: Request, response: Response, principal: Staff, session: DbSession, idempotency_key: IdempotencyHeader = None
) -> dict[str, Any]:
    return _write(
        session, principal, request, response, idempotency_key, action="community.promotion_decide", target_type="community_promotion", target=promotion_id, body=body,
        work=lambda: promotions.decide(session, actor_for(session, principal), promotion_id, body, _request_id(request)),
    )


# ---- decisions ----
# Last, so that its first path part does not catch ``/promotions/{id}/decisions``.


@router.post("/{target_kind}/{target_id}/decisions")
def staff_decide(
    target_kind: Literal["POST", "REPLY", "MEMBERSHIP", "COMMUNITY"], target_id: uuid.UUID, body: S.StaffDecisionIn, request: Request, response: Response,
    principal: Staff, session: DbSession, idempotency_key: IdempotencyHeader = None,
) -> dict[str, Any]:
    if target_kind == "COMMUNITY" and principal.role == "superadmin":
        require_recent_auth(principal)

    def work() -> dict[str, Any]:
        actor, request_id = actor_for(session, principal), _request_id(request)
        if target_kind == "COMMUNITY":
            access = communities.load_managed(session, actor, community_id=target_id, via_staff=True)
            if body.decision != "ARCHIVE":
                raise policy.invalid("decision")
            return communities.archive(
                session, actor, access, S.ArchiveIn(expected_version=body.expected_version, reason_code=body.reason_code), note=body.note, request_id=request_id
            )
        if target_kind == "MEMBERSHIP":
            return moderation.decide_member(session, actor, member_id=target_id, body=body, slug=None, request_id=request_id)
        return moderation.decide_content(session, actor, target_kind=target_kind, target_id=target_id, body=body, slug=None, request_id=request_id)

    return _write(
        session, principal, request, response, idempotency_key, action="community.decide", target_type=f"community_{target_kind.lower()}", target=target_id, body=body, work=work
    )
