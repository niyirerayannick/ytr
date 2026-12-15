from django.shortcuts import render
from django.db.models import Q

from .models import Book


def book_list(request):
    books = Book.objects.filter(is_published=True).filter(
        (Q(attachment__isnull=False) & ~Q(attachment="")) |
        (Q(external_link__isnull=False) & ~Q(external_link=""))
    )
    return render(request, "library/book_list.html", {"books": books})
