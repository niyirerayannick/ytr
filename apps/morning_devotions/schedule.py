"""Recurring live schedule, independent of published archive records.

Python weekdays: Monday=0, Tuesday=1, Friday=4. Live interval is [05:00, 06:20).
"""
from dataclasses import dataclass
from math import ceil
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

MORNING_DEVOTION_DAYS = (1, 4)
MORNING_DEVOTION_START = time(5, 0)
MORNING_DEVOTION_END = time(6, 20)
MORNING_DEVOTION_TIMEZONE = "Africa/Kigali"
MORNING_DEVOTION_MEET_URL = "https://meet.google.com/koo-htsj-sqo"
STARTING_SOON = timedelta(minutes=15)


@dataclass(frozen=True)
class MorningDevotionStatus:
    state: str
    current_session_start: datetime | None
    current_session_end: datetime | None
    next_session_start: datetime
    next_session_end: datetime
    display_start: datetime
    display_end: datetime
    refresh_at: datetime
    meet_url_if_live: str
    evaluated_at: datetime

    @property
    def refresh_after_seconds(self):
        return max(0, ceil((self.refresh_at - self.evaluated_at).total_seconds()))

    @property
    def is_live(self):
        return self.state == "live"

    @property
    def is_starting_soon(self):
        return self.state == "starting_soon"


def get_morning_devotion_status(now=None):
    now = now if now is not None else timezone.now()
    if timezone.is_naive(now):
        raise ValueError("An aware datetime is required")
    local = now.astimezone(ZoneInfo(MORNING_DEVOTION_TIMEZONE))
    today_start = datetime.combine(local.date(), MORNING_DEVOTION_START, local.tzinfo)
    today_end = datetime.combine(local.date(), MORNING_DEVOTION_END, local.tzinfo)
    scheduled_today = local.weekday() in MORNING_DEVOTION_DAYS
    live = scheduled_today and today_start <= local < today_end
    soon = scheduled_today and today_start - STARTING_SOON <= local < today_start
    state = "live" if live else "starting_soon" if soon else "finished" if scheduled_today and local >= today_end else "upcoming"
    # 'next' means the next future start, even while today's session is live.
    for offset in range(8):
        candidate = today_start + timedelta(days=offset)
        if candidate.weekday() in MORNING_DEVOTION_DAYS and candidate > local:
            next_start = candidate
            break
    next_end = datetime.combine(next_start.date(), MORNING_DEVOTION_END, local.tzinfo)
    display_start, display_end = (today_start, today_end) if live else (next_start, next_end)
    refresh_at = today_end if live else today_start if soon else next_start - STARTING_SOON
    if state == "finished":
        refresh_at = min(refresh_at, datetime.combine(local.date() + timedelta(days=1), time.min, local.tzinfo))
    return MorningDevotionStatus(
        state, today_start if scheduled_today else None, today_end if scheduled_today else None,
        next_start, next_end, display_start, display_end, refresh_at,
        MORNING_DEVOTION_MEET_URL if live else "", local,
    )


def recurring_devotion(request):
    return {"recurring_devotion": get_morning_devotion_status()}
