"""Recurring live schedule, independent of published archive records.

Python weekdays: Monday=0, Tuesday=1, Friday=4. Live interval is [05:00, 06:20).
"""
from dataclasses import dataclass
from math import ceil
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

@dataclass(frozen=True)
class MassDevotionEvent:
    name: str = "YouthTime Revival – Mass Devotion"
    weekdays: tuple = (1, 4)
    start: time = time(5, 0)
    end: time = time(6, 20)
    timezone: str = "Africa/Maputo"
    platform: str = "Google Meet"
    meeting_url: str = "https://meet.google.com/cae-pdzo-enp"
    description_en: str = "Join Youth Time Revival for Mass Devotion — a time of prayer, faith and fellowship with the Holy Spirit."
    description_rw: str = "Twifatanye na Youth Time Revival muri Mass Devotion — igihe cy’isengesho, kwizera no gusabana n’Umwuka Wera."

    @property
    def recurrence_en(self):
        names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        return "Every " + " and ".join(names[day] for day in self.weekdays)

    @property
    def recurrence_rw(self):
        names = ("wa Mbere", "wa Kabiri", "wa Gatatu", "wa Kane", "wa Gatanu", "wa Gatandatu", "Cyumweru")
        return "Buri " + " no ku".join(names[day] for day in self.weekdays)

    @property
    def recurrence_rule(self):
        names = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
        return "FREQ=WEEKLY;BYDAY=" + ",".join(names[day] for day in self.weekdays)


MASS_DEVOTION = MassDevotionEvent()
# Compatibility aliases for existing schedule callers; configuration lives above.
MORNING_DEVOTION_DAYS = MASS_DEVOTION.weekdays
MORNING_DEVOTION_START = MASS_DEVOTION.start
MORNING_DEVOTION_END = MASS_DEVOTION.end
MORNING_DEVOTION_TIMEZONE = MASS_DEVOTION.timezone
MORNING_DEVOTION_MEET_URL = MASS_DEVOTION.meeting_url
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
    event: MassDevotionEvent = MASS_DEVOTION

    @property
    def today_devotion_available(self):
        from apps.devotions.models import Devotion
        from django.db.models import Q
        now = timezone.localtime()
        return Devotion.objects.filter(
            status=Devotion.STATUS_PUBLISHED,
            date=now.date(),
        ).filter(Q(published_at__isnull=True) | Q(published_at__lte=now)).exists()

    @property
    def seconds_until_next(self):
        return max(0, ceil((self.next_session_start - self.evaluated_at).total_seconds()))

    @property
    def countdown(self):
        days, remainder = divmod(self.seconds_until_next, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)
        return {"days": days, "hours": hours, "minutes": minutes, "seconds": seconds}

    @property
    def timezone_label(self):
        minutes = int(self.display_start.utcoffset().total_seconds() / 60)
        sign = "+" if minutes >= 0 else "-"
        hours, remainder = divmod(abs(minutes), 60)
        offset = f"{hours}:{remainder:02d}" if remainder else str(hours)
        return f"{self.event.timezone} (UTC{sign}{offset})"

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
    event = MASS_DEVOTION
    now = now if now is not None else timezone.now()
    if timezone.is_naive(now):
        raise ValueError("An aware datetime is required")
    local = now.astimezone(ZoneInfo(event.timezone))
    today_start = datetime.combine(local.date(), event.start, local.tzinfo)
    today_end = datetime.combine(local.date(), event.end, local.tzinfo)
    scheduled_today = local.weekday() in event.weekdays
    live = scheduled_today and today_start <= local < today_end
    soon = scheduled_today and today_start - STARTING_SOON <= local < today_start
    state = "live" if live else "starting_soon" if soon else "finished" if scheduled_today and local >= today_end else "upcoming"
    # 'next' means the next future start, even while today's session is live.
    for offset in range(8):
        candidate = today_start + timedelta(days=offset)
        if candidate.weekday() in event.weekdays and candidate > local:
            next_start = candidate
            break
    next_end = datetime.combine(next_start.date(), event.end, local.tzinfo)
    display_start, display_end = (today_start, today_end) if live else (next_start, next_end)
    refresh_at = today_end if live else today_start if soon else next_start - STARTING_SOON
    if state == "finished":
        refresh_at = min(refresh_at, datetime.combine(local.date() + timedelta(days=1), time.min, local.tzinfo))
    return MorningDevotionStatus(
        state, today_start if scheduled_today else None, today_end if scheduled_today else None,
        next_start, next_end, display_start, display_end, refresh_at,
        event.meeting_url if live else "", local, event,
    )


def recurring_devotion(request):
    return {"recurring_devotion": get_morning_devotion_status()}
