"""Photos on posts (Community-Backend 5.3.15, 6.8; CD-1). The review photo pipeline, for images only.

The author of a waiting post asks for an upload address, sends the file to private quarantine storage and calls
``complete``; the server then reads the real file, re-encodes it without metadata and keeps that copy. Photos are
approved or rejected with the post. They are never part of a feed: a reader asks for one and gets a short-lived link.

Rows of removed photos are marked at once; their files are deleted by a job, so a decision never waits for Storage
and no file is forgotten when Storage is down.
"""

import logging
import tempfile
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.community import policy
from app.community import schemas as S
from app.community.blocks import blocked_between
from app.community.models import CommunityMedia, CommunityPost
from app.community.policy import Access, Actor, invalid
from app.errors import ApiError
from app.media import (
    ABANDONED_AFTER,
    IMAGE_MAX_BYTES,
    IMAGE_TYPES,
    LIVE_STATES,
    MediaRejected,
    process_image,
)
from app.storage import MEDIA_BUCKET, StorageClient, StorageUnavailable
from app.tours.policy import now

logger = logging.getLogger(__name__)

MAX_IMAGES = 3
LINK_SECONDS = 600


def storage_down() -> ApiError:
    return ApiError("SERVICE_UNAVAILABLE", headers={"Retry-After": "5"})


def _own_pending_post(session: Session, actor: Actor, post_id: uuid.UUID, *, write: bool = True) -> CommunityPost:
    """The author's waiting post, locked. Someone else's post is a 404."""
    place = session.execute(select(CommunityPost.community_id, CommunityPost.author_user_id).where(CommunityPost.id == post_id)).first()
    if place is None or place.author_user_id != actor.user_id:
        raise ApiError("NOT_FOUND")
    access = policy.load_readable(session, actor, community_id=place.community_id, lock="share", lock_member=True)
    if write:
        policy.require_post(actor, access)
    post = session.scalar(select(CommunityPost).where(CommunityPost.id == post_id).with_for_update().execution_options(populate_existing=True))
    if post is None:
        raise ApiError("NOT_FOUND")
    if post.status != "PENDING":
        raise ApiError("INVALID_TRANSITION")
    return post


def create_intent(session: Session, storage: StorageClient, actor: Actor, post_id: uuid.UUID, body: S.MediaIntentIn) -> dict[str, Any]:
    post = _own_pending_post(session, actor, post_id)
    if body.content_type not in IMAGE_TYPES:
        raise invalid("content_type")
    if body.size_bytes > IMAGE_MAX_BYTES:
        raise invalid("size_bytes", "TOO_LARGE")
    alt_text, caption = S.required_text(body.alt_text, "alt_text", 1, 250), S.optional_text(body.caption, "caption", 300)
    live = session.scalar(select(func.count()).select_from(CommunityMedia).where(CommunityMedia.post_id == post.id, CommunityMedia.state.in_(LIVE_STATES))) or 0
    if live >= MAX_IMAGES:
        raise invalid("content_type", "TOO_MANY")
    position = session.scalar(select(func.count()).select_from(CommunityMedia).where(CommunityMedia.post_id == post.id)) or 0
    media_id = uuid.uuid4()
    item = CommunityMedia(
        id=media_id, post_id=post.id, uploader_id=actor.user_id, kind="image", state="awaiting_upload", position=position, content_type=body.content_type,
        quarantine_key=f"quarantine/community/{post.id}/{media_id}", alt_text=alt_text, caption=caption, ownership_declared=True, created_at=now(),
    )
    session.add(item)
    session.flush()
    return {"media_id": str(media_id), "kind": "image", "upload_url": storage.signed_upload_url(item.quarantine_key, MEDIA_BUCKET), "max_bytes": IMAGE_MAX_BYTES}


def _locked(session: Session, post_id: uuid.UUID, media_id: uuid.UUID) -> CommunityMedia:
    item = session.scalar(
        select(CommunityMedia).where(CommunityMedia.id == media_id, CommunityMedia.post_id == post_id).with_for_update().execution_options(populate_existing=True)
    )
    if item is None or item.state == "removed":
        raise ApiError("NOT_FOUND")
    return item


def complete(session: Session, storage: StorageClient, actor: Actor, post_id: uuid.UUID, media_id: uuid.UUID) -> dict[str, Any]:
    """Check and process the upload. The file is fetched and re-encoded with no transaction open, so a slow download
    holds no lock; the post and the photo are then locked and checked again. A bad file marks the row ``removed`` and
    raises ``MediaRejected``; the route commits that state before it answers."""
    _own_pending_post(session, actor, post_id)
    item = _locked(session, post_id, media_id)
    if item.state != "awaiting_upload":
        return status(item)  # a retry after a lost response
    source, key = item.quarantine_key, f"processed/community/{post_id}/{media_id}.webp"
    session.commit()  # nothing is written yet: this only ends the transaction and its locks
    if not storage.exists(source, MEDIA_BUCKET):
        raise invalid("file", "NOT_UPLOADED")
    refused: MediaRejected | None = None
    picture, width, height = b"", 0, 0
    with tempfile.SpooledTemporaryFile(max_size=IMAGE_MAX_BYTES + 1) as spool:
        try:
            storage.download(source, spool, MEDIA_BUCKET, IMAGE_MAX_BYTES)
            spool.seek(0)
            picture, width, height = process_image(spool.read())
        except ValueError:
            refused = MediaRejected("TOO_LARGE")
        except MediaRejected as error:
            refused = error
    if refused is None:
        storage.upload(key, picture, "image/webp", MEDIA_BUCKET)
    try:
        _own_pending_post(session, actor, post_id)
        item = _locked(session, post_id, media_id)
    except ApiError:
        if refused is None:  # decided, withdrawn or removed meanwhile: keep no copy
            _delete_quietly(storage, key)
        raise
    if item.state != "awaiting_upload":
        return status(item)  # the same upload was completed twice at once
    if refused is not None:
        item.state = "removed"
        raise refused
    _delete_quietly(storage, source)
    item.processed_key, item.content_type, item.size_bytes = key, "image/webp", len(picture)
    item.width, item.height, item.state, item.uploaded_at = width, height, "pending", now()
    session.flush()
    return status(item)


def _delete_quietly(storage: StorageClient, key: str) -> None:
    try:
        storage.delete([key], MEDIA_BUCKET)
    except StorageUnavailable:
        logger.warning("community photo object not deleted now")


def status(item: CommunityMedia) -> dict[str, Any]:
    return {"id": str(item.id), "kind": "image", "state": item.state, "content_type": item.content_type, "width": item.width, "height": item.height}


def remove(session: Session, actor: Actor, post_id: uuid.UUID, media_id: uuid.UUID) -> None:
    """The author takes a photo off before the decision. Nothing but authorship is needed to remove one's own photo."""
    _own_pending_post(session, actor, post_id, write=False)
    _locked(session, post_id, media_id).state = "removed"
    session.flush()


def signed_read(session: Session, storage: StorageClient, post_id: uuid.UUID, media_id: uuid.UUID, *, states: tuple[str, ...]) -> dict[str, Any]:
    item = session.scalar(select(CommunityMedia).where(CommunityMedia.id == media_id, CommunityMedia.post_id == post_id, CommunityMedia.state.in_(states)))
    if item is None or item.processed_key is None:
        raise ApiError("NOT_FOUND")
    try:
        url = storage.signed_download_url(item.processed_key, MEDIA_BUCKET, LINK_SECONDS)
    except StorageUnavailable as error:
        raise storage_down() from error
    return {"url": url, "expires_at": S.iso(now() + timedelta(seconds=LINK_SECONDS))}


def member_read(session: Session, storage: StorageClient, actor: Actor, post_id: uuid.UUID, media_id: uuid.UUID) -> dict[str, Any]:
    """Approved photos for readers. Before approval only the author and the community's moderators see a photo,
    because a moderator cannot approve what they have not seen."""
    post = session.get(CommunityPost, post_id)
    if post is None:
        raise ApiError("NOT_FOUND")
    access: Access = policy.load_readable(session, actor, community_id=post.community_id)
    moderating = policy.can(actor, "community.moderate", access) and post.status in ("PENDING", "PUBLISHED", "HIDDEN")
    if post.author_user_id == actor.user_id or moderating:
        return signed_read(session, storage, post_id, media_id, states=("pending", "approved"))
    if post.status != "PUBLISHED" or blocked_between(session, actor.user_id, post.author_user_id):
        raise ApiError("NOT_FOUND")
    return signed_read(session, storage, post_id, media_id, states=("approved",))


def apply_decision(session: Session, post_id: uuid.UUID, *, approve: bool, actor_id: uuid.UUID) -> None:
    """Checked photos follow the post's decision; an upload that never finished is dropped. On an overturned
    rejection the photos rejected with the post come back with it."""
    moment = now()
    for item in session.scalars(
        select(CommunityMedia).where(CommunityMedia.post_id == post_id, CommunityMedia.state.in_(("awaiting_upload", "pending", "rejected"))).with_for_update()
    ):
        if item.state == "awaiting_upload":
            item.state = "removed"
            continue
        item.state, item.decided_by, item.decided_at = ("approved" if approve else "rejected"), actor_id, moment
    session.flush()


def remove_all(session: Session, post_id: uuid.UUID) -> None:
    """The post was withdrawn or its text erased: its photos go too."""
    session.execute(update(CommunityMedia).where(CommunityMedia.post_id == post_id, CommunityMedia.state != "removed").values(state="removed"))


def delete_files(session: Session, storage: StorageClient, moment: datetime, *, batch: int = 100) -> int:
    """Delete the stored files of removed photos, and of uploads nobody finished within a day. A Storage failure
    leaves the rows as they are for the next run."""
    due = list(
        session.scalars(
            select(CommunityMedia)
            .where(
                CommunityMedia.files_deleted_at.is_(None),
                or_(CommunityMedia.state == "removed", (CommunityMedia.state == "awaiting_upload") & (CommunityMedia.created_at < moment - ABANDONED_AFTER)),
            )
            .order_by(CommunityMedia.created_at)
            .limit(batch)
            .with_for_update(skip_locked=True)
        )
    )
    if not due:
        return 0
    storage.delete([key for item in due for key in (item.quarantine_key, item.processed_key) if key], MEDIA_BUCKET)
    for item in due:
        item.state, item.files_deleted_at = "removed", moment
    session.flush()
    return len(due)
