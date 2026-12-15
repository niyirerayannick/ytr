from django.db import migrations


def create_collections(apps, schema_editor):
    Series = apps.get_model("podcasts", "PodcastSeries")
    for order, name, slug in ((1, "Abba", "abba"), (2, "Altar Talks", "altar-talks")):
        Series.objects.get_or_create(
            slug=slug,
            defaults={"title_en": name, "title_rw": name, "order": order},
        )


class Migration(migrations.Migration):
    dependencies = [("podcasts", "0005_episode_cover_image")]
    operations = [migrations.RunPython(create_collections, migrations.RunPython.noop)]
