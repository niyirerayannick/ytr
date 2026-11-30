from django.urls import path

from . import views

app_name = "morning_devotions"

urlpatterns = [
    path("", views.morning_devotion_list, name="list"),
    path("live/status/", views.recurring_status, name="status"),
    path("live/join/", views.recurring_join, name="join"),
    path("live/calendar.ics", views.recurring_calendar_download, name="calendar"),
    path("<slug:slug>/", views.morning_devotion_detail, name="detail"),
    path("<slug:slug>/cover.png", views.morning_devotion_cover, name="cover"),
]
