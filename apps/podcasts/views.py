from django.db.models import Prefetch, Case, When, Value, IntegerField
from django.shortcuts import render

from .models import Episode, PodcastSeries


def podcast_list(request):
    published_episodes = Episode.objects.filter(status=Episode.STATUS_PUBLISHED)
    series_list = PodcastSeries.objects.annotate(
        launch_priority=Case(
            When(slug="abba", then=Value(0)),
            When(slug="altar-talks", then=Value(1)),
            default=Value(2), output_field=IntegerField(),
        )
    ).order_by("launch_priority", "order", "title_en").prefetch_related(
        Prefetch("episodes", queryset=published_episodes, to_attr="published_episodes")
    )
    return render(request, "podcasts/podcast_list.html", {"series_list": series_list})
