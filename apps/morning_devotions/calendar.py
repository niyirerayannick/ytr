"""Dependency-free iCalendar export for the centrally configured recurring event."""
from datetime import timezone


def _text(value):
    return value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def _fold(line):
    """RFC 5545 content lines: at most 75 UTF-8 octets, including continuation space."""
    lines, current = [], ""
    for character in line:
        if len((current + character).encode("utf-8")) > 75:
            lines.append(current)
            current = " "
        current += character
    return "\r\n".join([*lines, current])


def recurring_calendar(status, language="en"):
    event = status.event
    start = status.display_start
    end = status.display_end
    offset = start.strftime("%z")
    description = event.description_rw if language == "rw" else event.description_en
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Youth Time Revival//Mass Devotion//EN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "BEGIN:VTIMEZONE", f"TZID:{event.timezone}", f"X-LIC-LOCATION:{event.timezone}",
        "BEGIN:STANDARD", "DTSTART:19700101T000000", f"TZOFFSETFROM:{offset}",
        f"TZOFFSETTO:{offset}", f"TZNAME:{start.tzname()}", "END:STANDARD", "END:VTIMEZONE",
        "BEGIN:VEVENT", "UID:mass-devotion@youthtimerevival.rw",
        f"DTSTAMP:{status.evaluated_at.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART;TZID={event.timezone}:{start:%Y%m%dT%H%M%S}",
        f"DTEND;TZID={event.timezone}:{end:%Y%m%dT%H%M%S}",
        f"RRULE:{event.recurrence_rule}", f"SUMMARY:{_text(event.name)}",
        f"DESCRIPTION:{_text(description + chr(10) + event.meeting_url)}",
        f"LOCATION:{_text(event.platform + ' - ' + event.meeting_url)}",
        f"URL:{event.meeting_url}", "STATUS:CONFIRMED", "TRANSP:OPAQUE",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
