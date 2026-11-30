from datetime import datetime, time, timezone as dt_timezone
from dataclasses import replace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .schedule import get_morning_devotion_status, MORNING_DEVOTION_MEET_URL, MASS_DEVOTION
from .calendar import recurring_calendar
from .models import MorningDevotionSession

MAPUTO = ZoneInfo("Africa/Maputo")


class RecurringScheduleTests(SimpleTestCase):
    def test_countdown_and_rollover_at_both_boundaries(self):
        before = get_morning_devotion_status(datetime(2026, 10, 20, 4, 59, 59, tzinfo=MAPUTO))
        self.assertEqual(before.seconds_until_next, 1)
        self.assertEqual(before.countdown, {"days": 0, "hours": 0, "minutes": 0, "seconds": 1})
        live = get_morning_devotion_status(datetime(2026, 10, 20, 5, tzinfo=MAPUTO))
        self.assertTrue(live.is_live)
        self.assertEqual(live.next_session_start, datetime(2026, 10, 23, 5, tzinfo=MAPUTO))
        ended = get_morning_devotion_status(datetime(2026, 10, 20, 6, 20, tzinfo=MAPUTO))
        self.assertFalse(ended.is_live)
        self.assertEqual(ended.countdown, {"days": 2, "hours": 22, "minutes": 40, "seconds": 0})

    def test_schedule_and_calendar_follow_central_configuration(self):
        event = replace(MASS_DEVOTION, weekdays=(0, 3), start=time(8, 30), end=time(9, 45))
        with patch("apps.morning_devotions.schedule.MASS_DEVOTION", event):
            status = get_morning_devotion_status(datetime(2026, 10, 19, 8, 30, tzinfo=MAPUTO))
        self.assertTrue(status.is_live)
        self.assertEqual(status.event, event)
        self.assertEqual(status.display_end.hour, 9)
        self.assertEqual(status.display_end.minute, 45)
        calendar = recurring_calendar(status).replace("\r\n ", "")
        self.assertIn("RRULE:FREQ=WEEKLY;BYDAY=MO,TH", calendar)
        self.assertIn("DTSTART;TZID=Africa/Maputo:20261019T083000", calendar)

    def test_weekly_boundaries(self):
        cases = [
            (19, 12, 0, "upcoming", 20),
            (20, 4, 44, "upcoming", 20),
            (20, 4, 45, "starting_soon", 20),
            (20, 4, 59, "starting_soon", 20),
            (20, 5, 0, "live", 23),
            (20, 6, 19, "live", 23),
            (20, 6, 20, "finished", 23),
            (20, 6, 21, "finished", 23),
            (21, 12, 0, "upcoming", 23),
            (23, 5, 30, "live", 27),
            (23, 6, 20, "finished", 27),
            (24, 12, 0, "upcoming", 27),
            (25, 12, 0, "upcoming", 27),
        ]
        for day, hour, minute, state, next_day in cases:
            with self.subTest(day=day, hour=hour, minute=minute):
                status = get_morning_devotion_status(datetime(2026, 10, day, hour, minute, tzinfo=MAPUTO))
                self.assertEqual(status.state, state)
                self.assertEqual(status.next_session_start, datetime(2026, 10, next_day, 5, tzinfo=MAPUTO))
                self.assertEqual(status.meet_url_if_live, MORNING_DEVOTION_MEET_URL if state == "live" else "")
                self.assertEqual(status.next_session_end.hour, 6)
                self.assertEqual(status.next_session_end.minute, 20)

    @override_settings(TIME_ZONE="America/New_York")
    def test_utc_input_uses_maputo_and_ignores_server_timezone(self):
        status = get_morning_devotion_status(datetime(2026, 10, 20, 3, tzinfo=dt_timezone.utc))
        self.assertTrue(status.is_live)
        self.assertEqual(str(status.display_start.tzinfo), "Africa/Maputo")

    def test_month_and_year_rollover(self):
        status = get_morning_devotion_status(datetime(2027, 12, 31, 7, tzinfo=MAPUTO))
        self.assertEqual(status.next_session_start, datetime(2028, 1, 4, 5, tzinfo=MAPUTO))

    def test_last_live_second_and_refresh_duration(self):
        live = get_morning_devotion_status(datetime(2026, 10, 20, 6, 19, 59, tzinfo=MAPUTO))
        self.assertTrue(live.is_live)
        self.assertEqual(live.refresh_after_seconds, 1)
        soon = get_morning_devotion_status(datetime(2026, 10, 20, 4, 45, tzinfo=MAPUTO))
        self.assertEqual(soon.refresh_after_seconds, 900)
        self.assertEqual(soon.meet_url_if_live, '')

    def test_naive_input_rejected(self):
        with self.assertRaises(ValueError):
            get_morning_devotion_status(datetime(2026, 10, 20, 5))


class RecurringPageTests(TestCase):
    def test_meet_link_is_available_outside_scheduled_time(self):
        with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 19, 12, tzinfo=MAPUTO)):
            response = self.client.get("/")
        self.assertContains(response, f'data-mass-devotion-join href="{MASS_DEVOTION.meeting_url}"')
        self.assertContains(response, "Join Mass Devotion")
        self.assertContains(response, 'target="_blank" rel="noopener noreferrer"')
        self.assertNotContains(response, "data-mass-live-indicator")
        self.assertNotContains(response, 'class="home-prayer-today"')
        self.assertContains(response, MASS_DEVOTION.description_en)

    def test_recurring_calendar_download_in_both_languages(self):
        for lang in ("en", "rw"):
            with self.subTest(lang=lang), patch(
                "apps.morning_devotions.schedule.timezone.now",
                return_value=datetime(2026, 10, 20, 4, 59, tzinfo=MAPUTO),
            ):
                response = self.client.get(reverse("morning_devotions:calendar"), {"lang": lang})
                self.assertEqual(response.status_code, 200)
                self.assertIn("text/calendar", response["Content-Type"])
                self.assertIn("attachment", response["Content-Disposition"])
                self.assertIn("no-store", response["Cache-Control"])
                raw = response.content.decode()
                self.assertTrue(raw.endswith("\r\n"))
                self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in raw.split("\r\n")))
                calendar = raw.replace("\r\n ", "")
                for value in (
                    "BEGIN:VTIMEZONE", "TZID:Africa/Maputo", "TZOFFSETTO:+0200",
                    "DTSTART;TZID=Africa/Maputo:20261020T050000",
                    "DTEND;TZID=Africa/Maputo:20261020T062000",
                    "RRULE:FREQ=WEEKLY;BYDAY=TU,FR", "SUMMARY:" + MASS_DEVOTION.name,
                    "UID:mass-devotion@youthtimerevival.rw", "URL:" + MASS_DEVOTION.meeting_url,
                ):
                    self.assertIn(value, calendar)
                self.assertIn("Twifatanye" if lang == "rw" else "Join Youth Time Revival", calendar)
        self.assertEqual(self.client.get(reverse("morning_devotions:calendar"), {"lang": "invalid"}).status_code, 400)

    def test_calendar_starts_with_the_next_session_after_end(self):
        with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 20, 6, 20, tzinfo=MAPUTO)):
            response = self.client.get(reverse("morning_devotions:calendar"))
        self.assertContains(response, "DTSTART;TZID=Africa/Maputo:20261023T050000")

    def test_home_fragment_keeps_schedule_state_and_refresh_variant(self):
        for hour, minute, state in ((4, 44, "upcoming"), (4, 45, "starting_soon"), (5, 0, "live"), (6, 20, "finished")):
            with self.subTest(state=state), patch(
                "apps.morning_devotions.schedule.timezone.now",
                return_value=datetime(2026, 10, 20, hour, minute, tzinfo=MAPUTO),
            ):
                response = self.client.get(reverse("morning_devotions:status"), {"variant": "home"})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'data-recurring-devotion="home"')
                self.assertContains(response, "?variant=home")
                self.assertContains(response, "Africa/Maputo")
                self.assertContains(response, "5:00 AM")
                self.assertContains(response, "6:20 AM")
                self.assertContains(response, "Ukwakira")
                self.assertContains(response, "Ku wa Gatanu" if state == "finished" else "Ku wa Kabiri")
                self.assertEqual(b"data-mass-live-indicator" in response.content, state == "live")
                self.assertEqual(b"data-countdown-value" in response.content, state != "live")
                self.assertIn("no-store", response["Cache-Control"])

    def test_public_pages_and_member_card_share_schedule(self):
        user = get_user_model().objects.create_user(username="recurring-member")
        for hour, minute, live in ((4, 44, False), (4, 45, False), (5, 0, True), (6, 19, True), (6, 20, False)):
            with self.subTest(hour=hour, minute=minute):
                now = datetime(2026, 10, 20, hour, minute, tzinfo=MAPUTO)
                with patch("apps.morning_devotions.schedule.timezone.now", return_value=now):
                    self.client.logout()
                    for url in ("/", "/morning-devotions/", reverse("morning_devotions:status")):
                        response = self.client.get(url)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(b'data-devotion-join' in response.content, live)
                        if url == "/":
                            self.assertContains(response, MORNING_DEVOTION_MEET_URL)
                        else:
                            self.assertNotContains(response, MORNING_DEVOTION_MEET_URL)
                        self.assertIn("no-store", response["Cache-Control"])
                        if live:
                            self.assertContains(response, 'rel="noopener noreferrer"')
                    self.client.force_login(user)
                    response = self.client.get(reverse("dashboard:member"))
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(b'data-devotion-join' in response.content, live)
                    self.assertContains(response, 'js/recurring-devotion.js')
                    self.assertIn("no-store", response["Cache-Control"])

    def test_join_endpoint_rechecks_window_and_ignores_input(self):
        for hour, minute, live in ((4, 59, False), (5, 0, True), (6, 20, False)):
            with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 20, hour, minute, tzinfo=MAPUTO)):
                response = self.client.get(reverse("morning_devotions:join"), {"meet_url": "https://evil.example", "next": "https://evil.example"})
                self.assertEqual(response["Location"], MORNING_DEVOTION_MEET_URL if live else reverse("morning_devotions:list"))
                self.assertIn("no-store", response["Cache-Control"])

    def test_archive_retains_content_without_meeting_url(self):
        session = MorningDevotionSession.objects.create(
            title_en="Archive example", title_rw="Archive", slug="archive-example",
            start_datetime=datetime(2026, 10, 16, 5, tzinfo=MAPUTO),
            end_datetime=datetime(2026, 10, 16, 6, 20, tzinfo=MAPUTO),
            summary_en="Preserved written summary", meet_url="https://meet.google.com/old-meet-url",
            status=MorningDevotionSession.STATUS_PUBLISHED,
        )
        with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 20, 5, tzinfo=MAPUTO)):
            response = self.client.get(session.get_absolute_url())
        self.assertContains(response, "Preserved written summary")
        self.assertNotContains(response, "data-devotion-join")
        self.assertNotContains(response, "meet.google.com")
