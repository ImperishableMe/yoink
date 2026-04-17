from __future__ import annotations

from datetime import date, timedelta


WARN_AFTER_DAYS = 30


def check_staleness(build_date: date | None) -> str | None:
    """Return a warning string if build is stale, else None."""
    if build_date is None:
        return None
    age = date.today() - build_date
    if age > timedelta(days=WARN_AFTER_DAYS):
        return (
            f"[yellow]Warning:[/yellow] This yoink binary was built {age.days} days ago "
            f"(>{WARN_AFTER_DAYS}). Run with a newer release for the latest yt-dlp."
        )
    return None
