"""Community panel (Community-Backend 8.8): communities, posts per day, waiting work, open reports and auto-hides.

Counts only: no titles, text or names, and nothing that identifies a private community.
"""

from datetime import timedelta

from sqlalchemy import Date, cast, func, select

from app.community.models import (
    Community,
    CommunityJoinRequest,
    CommunityPost,
    CommunityReply,
    CommunityReport,
)
from app.community.moderation import SERIOUS, TASK_TYPES
from app.models import AuditEvent, ModerationTask
from app.ops.registry import (
    Panel,
    PanelContext,
    PanelResult,
    register,
    series,
    stat,
    table,
)


@register
class CommunityPanel(Panel):
    id = "community"
    title = {"bn": "কমিউনিটি", "en": "Community"}
    refresh_seconds = 60
    sources = ("postgres",)

    def collect(self, ctx: PanelContext) -> PanelResult:
        zone = ctx.settings.default_display_timezone
        today = ctx.now.astimezone(ctx.settings.display_tz).date()
        days = [today - timedelta(days=back) for back in range(ctx.days - 1, -1, -1)]
        written = cast(func.timezone(zone, CommunityPost.created_at), Date)
        hidden = cast(func.timezone(zone, AuditEvent.occurred_at), Date)
        with ctx.sessions() as session:
            communities = session.execute(select(Community.kind, Community.status, func.count()).group_by(Community.kind, Community.status).order_by(Community.kind, Community.status)).all()
            posts = session.execute(select(CommunityPost.status, func.count()).group_by(CommunityPost.status).order_by(CommunityPost.status)).all()
            per_day = {day: count for day, count in session.execute(select(written, func.count()).where(written >= days[0]).group_by(written))}
            hides = {day: count for day, count in session.execute(select(hidden, func.count()).where(AuditEvent.action == "community.auto_hidden", hidden >= days[0]).group_by(hidden))}
            waiting, oldest = session.execute(
                select(func.count(), func.min(ModerationTask.created_at)).where(ModerationTask.status == "open", ModerationTask.task_type.in_(TASK_TYPES))
            ).one()
            reports = session.execute(select(CommunityReport.reason, func.count()).where(CommunityReport.status == "OPEN").group_by(CommunityReport.reason).order_by(func.count().desc(), CommunityReport.reason)).all()
            replies = session.scalar(select(func.count()).select_from(CommunityReply).where(CommunityReply.status == "PUBLISHED")) or 0
            requests = session.scalar(select(func.count()).select_from(CommunityJoinRequest).where(CommunityJoinRequest.status == "PENDING")) or 0
            auto_hidden = session.scalar(
                select(func.count()).select_from(CommunityPost).where(CommunityPost.status == "HIDDEN", CommunityPost.hidden_by_report)
            ) or 0
        hours = int((ctx.now - oldest).total_seconds() // 3600) if oldest else 0
        serious = sum(count for reason, count in reports if reason in SERIOUS)
        return PanelResult(
            fresh={"postgres": ctx.now},
            blocks=[
                stat("queue", {"bn": "স্টাফের অপেক্ষমাণ কাজ", "en": "Waiting for staff"}, waiting),
                stat("queue_oldest_hours", {"bn": "সবচেয়ে পুরোনো কাজ (ঘণ্টা)", "en": "Oldest waiting (hours)"}, hours, level="warn" if hours >= 24 else "ok"),
                stat("serious_reports", {"bn": "খোলা গুরুতর রিপোর্ট", "en": "Open serious reports"}, serious, level="warn" if serious else "ok"),
                stat("auto_hidden", {"bn": "রিপোর্টে লুকানো পোস্ট", "en": "Posts hidden by a report"}, auto_hidden),
                stat("join_requests", {"bn": "অপেক্ষমাণ যোগদানের অনুরোধ", "en": "Join requests waiting"}, requests),
                stat("replies", {"bn": "প্রকাশিত উত্তর", "en": "Replies published"}, replies),
                series("posts_per_day", {"bn": "প্রতিদিনের পোস্ট", "en": "Posts per day"}, [(day.isoformat(), per_day.get(day, 0)) for day in days]),
                series("auto_hides_per_day", {"bn": "প্রতিদিন রিপোর্টে লুকানো", "en": "Hidden by a report per day"}, [(day.isoformat(), hides.get(day, 0)) for day in days]),
                table("communities", {"bn": "কমিউনিটি", "en": "Communities"}, ["kind", "status", "count"], [list(row) for row in communities]),
                table("posts_by_status", {"bn": "অবস্থা অনুযায়ী পোস্ট", "en": "Posts by status"}, ["status", "count"], [list(row) for row in posts]),
                table("open_reports", {"bn": "কারণ অনুযায়ী খোলা রিপোর্ট", "en": "Open reports by reason"}, ["reason", "count"], [list(row) for row in reports]),
            ],
        )
