"""Community rate limits (Community-Backend 6.6), on the durable counters of ``app.abuse``.

The burst guard is counted before anything else. A daily limit is counted by the service once the request is known
to be allowed and valid, so a typing mistake or a safe retry of an answered request does not use up the day, which
matters most where the limit is one private community a day. Counters commit on their own.

Posts, replies and reports are also counted per network, at ``community_network_limit_factor`` times the account
limit: mobile operators put thousands of people behind one address, so an equal limit would lock them all out.
"""

from dataclasses import dataclass

from fastapi import Request

from app import abuse, client_address, crypto
from app.auth.sessions import Principal
from app.config import get_settings
from app.errors import ApiError

LABEL = "abhijatri:community-limits:v1"
WRITES_MINUTE = abuse.Rule("community_writes_minute", 60, 30)
SHARE_FAILURES_HOUR = abuse.Rule("community_share_failures_hour", abuse.HOUR, 10)
READ_LIMIT = "120/minute"


def _key(value: str) -> bytes:
    return crypto.digest(LABEL, crypto.current_key_id(), value)


@dataclass(frozen=True)
class Meter:
    """The counters of one request: who is asking and from which network."""

    sessions: abuse.SessionFactory
    account: bytes
    network: bytes
    user: str

    def burst(self) -> None:
        abuse.enforce(self.sessions, [(WRITES_MINUTE, self.account)])

    def _daily(self, name: str, limit: int) -> None:
        """The network is counted only for what the account may still do. Counted together, one account that keeps
        trying after its own limit would use up the allowance of everyone behind the same address."""
        abuse.enforce(self.sessions, [(abuse.Rule(name, abuse.DAY, limit), self.account)])
        wide = limit * get_settings().community_network_limit_factor
        abuse.enforce(self.sessions, [(abuse.Rule(f"{name}_network", abuse.DAY, wide), self.network)])

    def post(self) -> None:
        self._daily("community_posts_day", get_settings().community_posts_per_day)

    def reply(self) -> None:
        self._daily("community_replies_day", get_settings().community_replies_per_day)

    def report(self) -> None:
        self._daily("community_reports_day", get_settings().community_reports_per_day)

    def private_create(self) -> None:
        rule = abuse.Rule("community_private_creates_day", abuse.DAY, get_settings().community_private_creates_per_day)
        abuse.enforce(self.sessions, [(rule, self.account)])

    def invitation(self, community_id: object) -> None:
        rule = abuse.Rule("community_invitations_day", abuse.DAY, get_settings().community_invitations_per_day)
        abuse.enforce(self.sessions, [(rule, _key(f"{community_id}:{self.user}"))])

    def share_guard(self) -> None:
        """Refuse before checking a token when this account has guessed too often."""
        wait = abuse.peek(self.sessions, SHARE_FAILURES_HOUR, self.account)
        if wait is not None:
            raise ApiError("RATE_LIMITED", headers={"Retry-After": str(wait)})

    def share_failed(self) -> None:
        abuse.hit(self.sessions, SHARE_FAILURES_HOUR, self.account)


def meter(sessions: abuse.SessionFactory, principal: Principal, request: Request) -> Meter:
    user = str(principal.user.id)
    return Meter(sessions, _key(user), client_address.network_digest(request), user)
