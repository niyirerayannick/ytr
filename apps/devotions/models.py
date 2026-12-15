from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from apps.core.models import ReviewableContent
from apps.core.uploads import validate_audio_upload


class Devotion(ReviewableContent):
    @property
    def reading_minutes(self):
        return max(1, (len((self.full_message_en or self.reflection_en).split()) + 199) // 200)
    date = models.DateField(unique=True)
    slug = models.SlugField(max_length=220, unique=True, blank=True)

    title_en = models.CharField(max_length=220, blank=True)
    title_rw = models.CharField(max_length=220, blank=True)
    verse_ref = models.CharField(max_length=120)
    verse_text_en = models.TextField()
    verse_text_rw = models.TextField()

    excerpt_en = models.TextField(blank=True)
    excerpt_rw = models.TextField(blank=True)
    reflection_en = models.TextField()
    reflection_rw = models.TextField()
    full_message_en = models.TextField(blank=True)
    full_message_rw = models.TextField(blank=True)

    prayer_en = models.TextField(blank=True)
    prayer_rw = models.TextField(blank=True)
    preacher = models.CharField(max_length=200, blank=True)
    audio_file = models.FileField(upload_to="devotions/audio/", blank=True, null=True, validators=[validate_audio_upload])
    audio_url = models.URLField(blank=True, null=True)

    is_featured = models.BooleanField(
        default=False,
        help_text="Mark as 'Today's Devotion'. If none is marked, the most recent by date is used.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.date} — {self.verse_ref}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.date}-{self.verse_ref}")
            slug = base
            i = 1
            while Devotion.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                i += 1
                slug = f"{base}-{i}"
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("devotions:detail", kwargs={"slug": self.slug})

    def has_language(self, lang):
        """Whether this devotion has real (non-empty) authored content in ``lang``.

        Used to gate sharing/repost so a missing translation degrades to
        "unavailable" instead of silently falling back to English text under
        a Kinyarwanda label.
        """
        if lang == "en":
            return bool(self.verse_text_en.strip() and self.reflection_en.strip())
        if lang == "rw":
            return bool(self.verse_text_rw.strip() and self.reflection_rw.strip())
        return False

    def share_excerpt(self, lang, max_words=45):
        """A short, word-wrapped excerpt of the reflection for share text/cards."""
        text = self.reflection_rw if lang == "rw" else self.reflection_en
        words = text.split()
        if len(words) <= max_words:
            return text.strip()
        return " ".join(words[:max_words]) + "…"
