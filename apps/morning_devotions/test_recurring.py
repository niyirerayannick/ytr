from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .schedule import get_morning_devotion_status, MORNING_DEVOTION_MEET_URL
from .models import MorningDevotionSession

KIGALI = ZoneInfo("Africa/Kigali")


class RecurringScheduleTests(SimpleTestCase):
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
                status = get_morning_devotion_status(datetime(2026, 10, day, hour, minute, tzinfo=KIGALI))
                self.assertEqual(status.state, state)
                self.assertEqual(status.next_session_start, datetime(2026, 10, next_day, 5, tzinfo=KIGALI))
                self.assertEqual(status.meet_url_if_live, MORNING_DEVOTION_MEET_URL if state == "live" else "")
                self.assertEqual(status.next_session_end.hour, 6)
                self.assertEqual(status.next_session_end.minute, 20)

    @override_settings(TIME_ZONE="America/New_York")
    def test_utc_input_uses_kigali_and_ignores_server_timezone(self):
        status = get_morning_devotion_status(datetime(2026, 10, 20, 3, tzinfo=dt_timezone.utc))
        self.assertTrue(status.is_live)
        self.assertEqual(str(status.display_start.tzinfo), "Africa/Kigali")

    def test_month_and_year_rollover(self):
        status = get_morning_devotion_status(datetime(2027, 12, 31, 7, tzinfo=KIGALI))
        self.assertEqual(status.next_session_start, datetime(2028, 1, 4, 5, tzinfo=KIGALI))

    def test_last_live_second_and_refresh_duration(self):
        live = get_morning_devotion_status(datetime(2026, 10, 20, 6, 19, 59, tzinfo=KIGALI))
        self.assertTrue(live.is_live)
        self.assertEqual(live.refresh_after_seconds, 1)
        soon = get_morning_devotion_status(datetime(2026, 10, 20, 4, 45, tzinfo=KIGALI))
        self.assertEqual(soon.refresh_after_seconds, 900)
        self.assertEqual(soon.meet_url_if_live, '')

    def test_naive_input_rejected(self):
        with self.assertRaises(ValueError):
            get_morning_devotion_status(datetime(2026, 10, 20, 5))


class RecurringPageTests(TestCase):
    def test_public_pages_and_member_card_share_schedule(self):
        user = get_user_model().objects.create_user(username="recurring-member")
        for hour, minute, live in ((4, 44, False), (4, 45, False), (5, 0, True), (6, 19, True), (6, 20, False)):
            with self.subTest(hour=hour, minute=minute):
                now = datetime(2026, 10, 20, hour, minute, tzinfo=KIGALI)
                with patch("apps.morning_devotions.schedule.timezone.now", return_value=now):
                    self.client.logout()
                    for url in ("/", "/morning-devotions/", reverse("morning_devotions:status")):
                        response = self.client.get(url)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(b'data-devotion-join' in response.content, live)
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
            with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 20, hour, minute, tzinfo=KIGALI)):
                response = self.client.get(reverse("morning_devotions:join"), {"meet_url": "https://evil.example", "next": "https://evil.example"})
                self.assertEqual(response["Location"], MORNING_DEVOTION_MEET_URL if live else reverse("morning_devotions:list"))
                self.assertIn("no-store", response["Cache-Control"])

    def test_archive_retains_content_without_meeting_url(self):
        session = MorningDevotionSession.objects.create(
            title_en="Archive example", title_rw="Archive", slug="archive-example",
            start_datetime=datetime(2026, 10, 16, 5, tzinfo=KIGALI),
            end_datetime=datetime(2026, 10, 16, 6, 20, tzinfo=KIGALI),
            summary_en="Preserved written summary", meet_url="https://meet.google.com/old-meet-url",
            status=MorningDevotionSession.STATUS_PUBLISHED,
        )
        with patch("apps.morning_devotions.schedule.timezone.now", return_value=datetime(2026, 10, 20, 5, tzinfo=KIGALI)):
            response = self.client.get(session.get_absolute_url())
        self.assertContains(response, "Preserved written summary")
        self.assertNotContains(response, "data-devotion-join")
        self.assertNotContains(response, "meet.google.com")
