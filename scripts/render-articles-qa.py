"""Render zero/one/many editorial scenarios in an isolated, disposable Django test DB.

Never seed or edit the working database. Synthetic fixtures are for QA only.
Existing repository article text and branding assets provide the source material.
"""
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import Client, override_settings
from django.test.runner import DiscoverRunner

from apps.articles.models import Article, Author, Category

root = Path("test-results/article-fixtures")
root.mkdir(parents=True, exist_ok=True)
source = json.loads(Path("apps/core/management/data/creation_of_man.json").read_text(encoding="utf-8"))
image_bytes = Path("static/branding/social-default.png").read_bytes()
runner = DiscoverRunner(verbosity=0, interactive=False)
original_counts = (Article.objects.count(), Author.objects.count(), Category.objects.count())
original_database_name = connections["default"].settings_dict["NAME"]
database_config = runner.setup_databases()
manifest = {}
try:
    with tempfile.TemporaryDirectory(prefix="ytr-editorial-qa-") as media, override_settings(
        MEDIA_ROOT=media, KINYARWANDA_ENABLED=True, ALLOWED_HOSTS=["testserver", "127.0.0.1"],
    ):
        client = Client()

        def capture(case, path, filename):
            response = client.get(path)
            assert response.status_code == 200, (path, response.status_code)
            destination = root / case / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(response.content)
            manifest[case]["routes"][path] = {"file": f"{case}/{filename}", "type": response["Content-Type"]}

        def record_images(case):
            for item in Article.objects.filter(status="published").exclude(cover_image=""):
                path = item.cover_image.url
                (root / case / f"original-{item.pk}.png").write_bytes(image_bytes)
                manifest[case]["images"][path] = {"file": f"{case}/original-{item.pk}.png", "type": "image/png"}
                for width in (320, 640, 960, 1440):
                    path = f"/articles/{item.slug}/image/{width}/"
                    response = client.get(path)
                    assert response.status_code == 200
                    filename = f"{case}/{item.pk}-{width}.webp"
                    (root / filename).write_bytes(response.content)
                    manifest[case]["images"][path] = {"file": filename, "type": "image/webp"}

        def record_case(case):
            manifest[case] = {"routes": {}, "images": {}}
            capture(case, "/", "home.html")
            capture(case, "/articles/", "list.html")
            capture(case, "/articles/?q=prayer", "search.html")
            capture(case, "/articles/?q=prayer&page=2", "search-page-2.html")
            capture(case, "/articles/?q=not-present-anywhere", "empty-search.html")
            capture(case, "/articles/?page=2", "page-2.html")
            capture(case, "/articles/?category=scripture", "category-scripture.html")
            capture(case, "/articles/?category=prayer", "category-prayer.html")
            capture(case, "/articles/?category=prayer&q=prayer", "category-search.html")
            for item in Article.objects.filter(status="published"):
                capture(case, item.get_absolute_url(), f"detail-{item.slug}.html")
            record_images(case)

        record_case("zero")
        author = Author.objects.create(name="QA Author", bio_en="Author biography from an isolated test fixture.", bio_rw="Umwirondoro w’umwanditsi wo mu igerageza.")
        scripture = Category.objects.create(name_en="Scripture", name_rw="Ibyanditswe Byera")
        prayer = Category.objects.create(name_en="Prayer", name_rw="Isengesho")
        article = Article.objects.create(
            **{key: source[key] for key in ("title_en", "title_rw", "hook_en", "hook_rw", "body_en", "body_rw")},
            slug="qa-creation-of-man", author=author, category=scripture, is_featured=True, status="published",
            published_at=datetime(2026, 11, 30, 6, tzinfo=ZoneInfo("Africa/Maputo")),
            cover_image=SimpleUploadedFile("qa-existing-brand.png", image_bytes, content_type="image/png"),
        )
        record_case("one")
        headings = ["Growing in the Word", "A life of prayer", "Learning to listen", "Faith in everyday life", "Walking in wisdom", "The secret place", "Grace and discipleship", "Fellowship with the Holy Spirit", "A generation revived", "Built on Scripture", "Pursuing the life of God"]
        for number, title in enumerate(headings, 2):
            Article.objects.create(
                title_en=title, title_rw="Inyandiko y’igerageza " + str(number),
                slug=f"qa-reflection-{number}", hook_en="An isolated QA reflection about prayer, Scripture and the life of God.",
                hook_rw="Inyandiko y’igerageza ku isengesho no ku Ijambo ry’Imana.",
                body_en=source["body_en"][:2500], body_rw=source["body_rw"][:1800],
                author=author if number % 2 else None,
                category=prayer if number % 2 else scripture,
                status="published", published_at=article.published_at - timedelta(days=number),
                cover_image=SimpleUploadedFile(f"qa-brand-{number}.png", image_bytes, content_type="image/png") if number == 2 else "",
            )
        Article.objects.create(title_en="QA unpublished secret", title_rw="Umushinga", hook_en="Secret", hook_rw="Secret", body_en="Private", body_rw="Private", status="draft")
        record_case("many")
        manifest["preview"] = {"routes": {}, "images": manifest["many"]["images"]}
        with override_settings(KINYARWANDA_ENABLED=False):
            capture("preview", "/", "home.html")
            capture("preview", "/articles/", "list.html")
            capture("preview", article.get_absolute_url(), "detail.html")
        article.title_en = "A long editorial title about learning to embrace the life of God through prayer, Scripture and fellowship with the Holy Spirit"
        article.title_rw = "Umutwe muremure w’inyandiko ku gusabana n’Imana binyuze mu isengesho, Ibyanditswe Byera no kubana n’Umwuka Wera"
        rich = """## Rooted in Scripture

The existing article content remains below. This introduction exercises **emphasis**, *reflection* and [a Scripture reference](https://www.biblegateway.com/).

> Be still, and know that I am God.

- Prayer
- Faith
- Fellowship

| Scripture | Reflection | Response |
| --- | --- | --- |
| Psalm 46:10 | Be still | Make room for prayer |

![Youth Time Revival branding](/static/branding/social-default.png)

"""
        article.body_en = rich + source["body_en"]
        article.body_rw = "## Gushinga imizi mu Ijambo\n\n> Tuza umenye ko ndi Imana.\n\n- Isengesho\n- Kwizera\n- Ubusabane\n\n" + source["body_rw"]
        article.save()
        record_case("long")
        article.cover_image = "articles/qa-missing-file.png"
        article.save()
        manifest["broken"] = {"routes": {}, "images": {}}
        capture("broken", article.get_absolute_url(), "detail.html")
        user = get_user_model().objects.create_user(username="qa-editorial-reader")
        client.force_login(user)
        capture("long", article.get_absolute_url() + "?signed-in=1", "authenticated-detail.html")
finally:
    runner.teardown_databases(database_config)
    # SQLite's test backend deliberately keeps in-memory connections open.
    connections["default"].settings_dict["NAME"] = original_database_name
    connections["default"].close()

assert (Article.objects.count(), Author.objects.count(), Category.objects.count()) == original_counts, "Working records changed"
(root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("Editorial QA fixtures rendered in a disposable test database. Working article/author counts unchanged:", original_counts)
