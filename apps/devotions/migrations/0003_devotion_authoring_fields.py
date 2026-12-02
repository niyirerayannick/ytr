import apps.core.uploads
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("devotions", "0002_devotion_published_at_devotion_review_note_and_more"),
    ]

    operations = [
        migrations.AddField(model_name="devotion", name="title_en", field=models.CharField(blank=True, max_length=220)),
        migrations.AddField(model_name="devotion", name="title_rw", field=models.CharField(blank=True, max_length=220)),
        migrations.AddField(model_name="devotion", name="excerpt_en", field=models.TextField(blank=True)),
        migrations.AddField(model_name="devotion", name="excerpt_rw", field=models.TextField(blank=True)),
        migrations.AddField(model_name="devotion", name="full_message_en", field=models.TextField(blank=True)),
        migrations.AddField(model_name="devotion", name="full_message_rw", field=models.TextField(blank=True)),
        migrations.AddField(model_name="devotion", name="preacher", field=models.CharField(blank=True, max_length=200)),
        migrations.AddField(model_name="devotion", name="audio_file", field=models.FileField(blank=True, null=True, upload_to="devotions/audio/", validators=[apps.core.uploads.validate_audio_upload])),
        migrations.AddField(model_name="devotion", name="audio_url", field=models.URLField(blank=True, null=True)),
        migrations.AlterField(model_name="devotion", name="prayer_en", field=models.TextField(blank=True)),
        migrations.AlterField(model_name="devotion", name="prayer_rw", field=models.TextField(blank=True)),
    ]
