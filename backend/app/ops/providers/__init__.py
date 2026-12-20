"""Every dashboard panel. Importing a module registers its panel (System-Monitoring-Dashboard 6.1)."""

from app.ops.providers import (
    community,
    content,
    health,
    members,
    notifications,
    reviews,
    traffic,
    visitors,
)

__all__ = ["community", "content", "health", "members", "notifications", "reviews", "traffic", "visitors"]
