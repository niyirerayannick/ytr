from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from pathlib import Path

from apps.core.icons import ICON_CHOICES
from apps.core.uploads import validate_image_upload


def validate_resource_file(value):
    allowed = {".pdf", ".epub", ".docx", ".pptx", ".mp3", ".mp4"}
    if Path(value.name).suffix.lower() not in allowed:
        raise ValidationError("Upload a PDF, EPUB, DOCX, PPTX, MP3 or MP4 file.")
    if value.size > 50 * 1024 * 1024:
        raise ValidationError("Resource files must be 50 MB or smaller.")
    signatures = {
        ".pdf": lambda data: data.startswith(b"%PDF-"),
        ".epub": lambda data: data.startswith(b"PK\x03\x04"),
        ".docx": lambda data: data.startswith(b"PK\x03\x04"),
        ".pptx": lambda data: data.startswith(b"PK\x03\x04"),
        ".mp3": lambda data: data.startswith(b"ID3") or (len(data) > 1 and data[0] == 0xff and data[1] & 0xe0 == 0xe0),
        ".mp4": lambda data: len(data) > 8 and data[4:8] == b"ftyp",
    }
    position = value.tell()
    header = value.read(12)
    value.seek(position)
    if not signatures[Path(value.name).suffix.lower()](header):
        raise ValidationError("The file does not match its extension.")


class Book(models.Model):
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="library_submissions")
    author = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=100, blank=True)
    resource_type = models.CharField(max_length=50, blank=True)
    attachment = models.FileField(upload_to="library/", blank=True, null=True, validators=[validate_resource_file])
    is_published = models.BooleanField(default=False)
    title_en = models.CharField(max_length=200)
    title_rw = models.CharField(max_length=200)
    description_en = models.TextField(blank=True)
    description_rw = models.TextField(blank=True)

    cover_image = models.ImageField(upload_to="books/", blank=True, null=True, validators=[validate_image_upload])
    icon = models.CharField(max_length=30, choices=ICON_CHOICES, default="book")
    color = models.CharField(max_length=20, default="#241A3D")

    external_link = models.URLField(blank=True, null=True)
    link_label_en = models.CharField(max_length=100, blank=True)
    link_label_rw = models.CharField(max_length=100, blank=True)

    order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.is_published and not (self.attachment or self.external_link):
            raise ValidationError("Add a file or external link before publishing this resource.")

    class Meta:
        ordering = ["order", "title_en"]

    def __str__(self):
        return self.title_en
