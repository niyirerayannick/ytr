from django.test import TestCase
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from .models import Book


class BookListViewTests(TestCase):
    def test_book_list_loads_when_empty(self):
        response = self.client.get(reverse("library:list"))
        self.assertEqual(response.status_code, 200)

    def test_book_list_shows_approved_resources_only(self):
        Book.objects.create(title_en="Draft", title_rw="Draft")
        Book.objects.create(title_en="Bibiliya Yera (The Bible)", title_rw="Bibiliya Yera", is_published=True, external_link="https://example.org/resource")
        response = self.client.get(reverse("library:list"))
        self.assertContains(response, "Bibiliya Yera")
        self.assertNotContains(response, "Draft")

    def test_upload_rejects_unsupported_file(self):
        book = Book(title_en="Resource", title_rw="Resource", attachment=SimpleUploadedFile("bad.exe", b"x"))
        with self.assertRaises(ValidationError):
            book.full_clean()

    def test_upload_rejects_disguised_pdf(self):
        book = Book(title_en="Resource", title_rw="Resource", attachment=SimpleUploadedFile("bad.pdf", b"not a PDF", content_type="application/pdf"))
        with self.assertRaises(ValidationError):
            book.full_clean()
