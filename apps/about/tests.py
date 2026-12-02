from django.test import TestCase
from django.urls import reverse

from .models import SevenMountain


class AboutViewTests(TestCase):
    def test_about_loads(self):
        response = self.client.get(reverse("about:about"))
        self.assertEqual(response.status_code, 200)

    def test_about_shows_mountains(self):
        SevenMountain.objects.create(
            name_en="Politics", name_rw="Politiki",
            description_en="d", description_rw="d",
        )
        response = self.client.get(reverse("about:about"))
        self.assertContains(response, "Politics")

    def test_approved_copy_does_not_use_or_overwrite_historical_mountains(self):
        mountain = SevenMountain.objects.create(
            name_en="Finance", name_rw="Imari",
            description_en="Historical copy", description_rw="Historical copy",
        )
        response = self.client.get(reverse("about:about"))
        self.assertEqual(
            [m["name_en"] for m in response.context["mountains"]],
            ["Politics", "Entertainment", "Education", "Health", "Family", "Religion", "Business"],
        )
        for item in response.context["mountains"][-3:]:
            self.assertFalse(item.get("description_en"))
            self.assertFalse(item.get("description_rw"))
        self.assertNotContains(response, "Historical copy")
        self.assertContains(response, "Youth Time Revival")
        self.assertNotContains(response, "Kinyarwanda translation draft:")
        mountain.refresh_from_db()
        self.assertEqual(mountain.name_en, "Finance")
        self.assertEqual(mountain.description_en, "Historical copy")
