from django.contrib import admin

from .models import Book


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title_en", "author", "category", "resource_type", "is_published", "order")
    list_filter = ("is_published", "resource_type", "category")
    search_fields = ("title_en", "title_rw", "description_en", "description_rw")
