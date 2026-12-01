from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Article, Author, Category

User = get_user_model()


class ArticleModelTests(TestCase):
    def test_slug_is_auto_generated(self):
        article = Article.objects.create(
            title_en="Sent, Not Hidden", title_rw="Twoherejwe",
            hook_en="hook", hook_rw="hook",
            body_en="Body.", body_rw="Body.",
            status=Article.STATUS_PUBLISHED, published_at="2024-01-01T00:00:00Z",
        )
        self.assertEqual(article.slug, "sent-not-hidden")

    def test_related_articles_excludes_self(self):
        a1 = Article.objects.create(
            title_en="First", title_rw="Mbere", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b",
            status=Article.STATUS_PUBLISHED, published_at="2024-01-01T00:00:00Z",
        )
        a2 = Article.objects.create(
            title_en="Second", title_rw="Kabiri", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b",
            status=Article.STATUS_PUBLISHED, published_at="2024-01-02T00:00:00Z",
        )
        related = list(a1.related_articles())
        self.assertIn(a2, related)
        self.assertNotIn(a1, related)

    def test_draft_is_excluded_from_related_articles(self):
        a1 = Article.objects.create(
            title_en="First", title_rw="Mbere", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b",
            status=Article.STATUS_PUBLISHED, published_at="2024-01-01T00:00:00Z",
        )
        Article.objects.create(
            title_en="Draft One", title_rw="Umushinga", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b", status=Article.STATUS_DRAFT,
        )
        related = list(a1.related_articles())
        self.assertEqual(related, [])


class ArticleViewTests(TestCase):
    def setUp(self):
        self.article = Article.objects.create(
            title_en="Not in the Masses", title_rw="Ntibiri mu Bwinshi",
            hook_en="hook", hook_rw="hook",
            body_en="Paragraph one.\n\nParagraph two.", body_rw="Paragraph rw.",
            status=Article.STATUS_PUBLISHED, published_at="2024-01-01T00:00:00Z",
        )

    def test_article_list_loads(self):
        response = self.client.get(reverse("articles:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Not in the Masses")

    def test_article_detail_loads(self):
        response = self.client.get(self.article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paragraph one.")

    def test_article_detail_404_for_unknown_slug(self):
        response = self.client.get(reverse("articles:detail", kwargs={"slug": "does-not-exist"}))
        self.assertEqual(response.status_code, 404)

    def test_draft_article_404s_on_public_detail_page(self):
        draft = Article.objects.create(
            title_en="Draft Article", title_rw="Umushinga", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b", status=Article.STATUS_DRAFT,
        )
        response = self.client.get(draft.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_pending_article_not_listed_publicly(self):
        Article.objects.create(
            title_en="Pending Article", title_rw="Umushinga", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b", status=Article.STATUS_PENDING,
        )
        response = self.client.get(reverse("articles:list"))
        self.assertNotContains(response, "Pending Article")

    def test_anonymous_article_detail_is_marked_cacheable_for_offline_reading(self):
        response = self.client.get(self.article.get_absolute_url())
        self.assertEqual(response.headers.get("X-YTR-Public-Cache"), "1")

    def test_authenticated_article_detail_is_never_marked_cacheable(self):
        User.objects.create_user("reader", "reader@example.com", "password123", is_active=True)
        self.client.force_login(User.objects.get(username="reader"))
        response = self.client.get(self.article.get_absolute_url())
        self.assertNotIn("X-YTR-Public-Cache", response.headers)

    def test_draft_article_404_is_never_marked_cacheable(self):
        draft = Article.objects.create(
            title_en="Draft Article", title_rw="Umushinga", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b", status=Article.STATUS_DRAFT,
        )
        response = self.client.get(draft.get_absolute_url())
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("X-YTR-Public-Cache", response.headers)

    def test_pending_article_404_is_never_marked_cacheable(self):
        pending = Article.objects.create(
            title_en="Pending Article", title_rw="Umushinga", hook_en="h", hook_rw="h",
            body_en="b", body_rw="b", status=Article.STATUS_PENDING,
        )
        response = self.client.get(reverse("articles:detail", kwargs={"slug": pending.slug}))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("X-YTR-Public-Cache", response.headers)


class ArticleSeedTests(TestCase):
    def test_seed_replaces_all_articles_and_is_repeatable(self):
        import io
        from django.core.management import call_command

        Article.objects.create(
            title_en="Old article", title_rw="Old", hook_en="h", hook_rw="h",
            body_en="old", body_rw="old", status=Article.STATUS_DRAFT,
        )
        call_command("seed_demo_content", stdout=io.StringIO())
        article = Article.objects.get()
        self.assertEqual(article.slug, "creation-of-man")
        self.assertEqual(article.status, Article.STATUS_PUBLISHED)
        self.assertTrue(article.is_featured)
        self.assertIn("Perfect Union", article.body_en)
        self.assertIn("Twaremewe kuba mu busabane bwuzuye", article.body_rw)
        article.full_clean()
        original_pk, published_at = article.pk, article.published_at
        call_command("seed_demo_content", stdout=io.StringIO())
        article = Article.objects.get()
        self.assertEqual(article.pk, original_pk)
        self.assertEqual(article.published_at, published_at)
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Creation of Man")
        self.assertContains(response, "Twaremewe kuba mu busabane bwuzuye")

class ArticleEditorialTests(TestCase):
    def test_categories_are_optional_and_deleting_one_preserves_articles(self):
        category = Category.objects.create(name_en="Scripture", name_rw="Ibyanditswe Byera")
        self.assertEqual(category.slug, "scripture")
        item = self.article(category=category)
        category.delete()
        item.refresh_from_db()
        self.assertIsNone(item.category)
        self.assertEqual(item.status, Article.STATUS_PUBLISHED)
        self.assertEqual(self.client.get(item.get_absolute_url()).status_code, 200)

    def test_category_filter_combines_with_search_and_preserves_pagination(self):
        scripture = Category.objects.create(name_en="Scripture", name_rw="Ibyanditswe")
        prayer = Category.objects.create(name_en="Prayer", name_rw="Isengesho")
        private = Category.objects.create(name_en="Private category")
        for number in range(1, 13):
            self.article(number, category=scripture)
        self.article(13, category=prayer)
        self.article(14, category=private, status=Article.STATUS_DRAFT)
        response = self.client.get(reverse("articles:list"), {"category": "scripture", "q": "Grace"})
        self.assertEqual(response.context["page_obj"].paginator.count, 12)
        self.assertTrue(all(item.category == scripture for item in response.context["articles"]))
        self.assertIn("q=Grace", response.context["pagination"]["next_url"])
        self.assertIn("category=scripture", response.context["pagination"]["next_url"])
        self.assertContains(response, "Ibyanditswe")
        self.assertNotContains(response, "Private category")
        self.assertEqual(self.client.get(reverse("articles:list"), {"category": "not-real"}).context["page_obj"].paginator.count, 0)

    def article(self, number=1, **overrides):
        values = dict(
            title_en=f"Reflection {number}", title_rw=f"Inyandiko {number}",
            hook_en="An invitation to grow in Scripture.", hook_rw="Gukura mu Ijambo.",
            body_en="Grace and prayer. " * 220, body_rw="Ijambo n'isengesho. " * 50,
            status=Article.STATUS_PUBLISHED,
            published_at=f"2026-01-{number:02d}T06:00:00Z",
        )
        values.update(overrides)
        return Article.objects.create(**values)

    def test_home_hides_empty_articles_and_features_a_single_published_article(self):
        response = self.client.get("/")
        self.assertNotContains(response, 'id="home-journal-title"')
        item = self.article()
        self.article(2, status=Article.STATUS_DRAFT)
        response = self.client.get("/")
        self.assertEqual(list(response.context["articles"]), [item])
        self.assertContains(response, "journal-featured-home")
        self.assertContains(response, "Truth that transforms lives.")

    def test_home_shows_only_three_latest_published_articles(self):
        items = [self.article(n, is_featured=n == 1) for n in range(1, 7)]
        self.article(7, status=Article.STATUS_PENDING)
        response = self.client.get("/")
        self.assertEqual(list(response.context["articles"]), list(reversed(items[-3:])))

    def test_pagination_includes_featured_article_in_nine_and_no_duplicates(self):
        items = [self.article(n, is_featured=n == 1) for n in range(1, 13)]
        first = self.client.get(reverse("articles:list"))
        second = self.client.get(reverse("articles:list"), {"page": 2})
        self.assertEqual(first.context["featured_article"], items[0])
        self.assertEqual(len(first.context["articles"]), 8)
        self.assertEqual(len(second.context["articles"]), 3)
        first_ids = {first.context["featured_article"].pk, *[a.pk for a in first.context["articles"]]}
        second_ids = {a.pk for a in second.context["articles"]}
        self.assertFalse(first_ids & second_ids)
        self.assertEqual(len(first_ids | second_ids), 12)
        self.assertEqual(self.client.get(reverse("articles:list"), {"page": "bad"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("articles:list"), {"page": 100}).status_code, 200)

    def test_search_uses_both_languages_and_preserves_encoded_query(self):
        for n in range(1, 13):
            self.article(n, body_rw="Ubuntu & isengesho")
        self.article(13, body_rw="Ubuntu & isengesho", status=Article.STATUS_DRAFT)
        response = self.client.get(reverse("articles:list"), {"q": "Ubuntu & isengesho"})
        self.assertEqual(response.context["page_obj"].paginator.count, 12)
        self.assertIsNone(response.context["featured_article"])
        self.assertIn("q=Ubuntu+%26+isengesho", response.context["pagination"]["next_url"])
        self.assertEqual(len(response.context["articles"]), 9)
        empty = self.client.get(reverse("articles:list"), {"q": "missing"})
        self.assertContains(empty, "No matching articles.")
        self.assertNotContains(empty, "Reflection 13")

    def test_reading_time_comes_from_visible_text_and_is_language_specific(self):
        from .presentation import reading_minutes
        self.assertEqual(reading_minutes("<p>" + "word " * 201 + "</p>"), 2)
        self.assertEqual(reading_minutes("# Title\n\n" + "word " * 400), 3)
        self.assertIsNone(reading_minutes(""))
        item = self.article(body_en="word " * 401, body_rw="ijambo " * 40)
        self.assertEqual(item.reading_minutes_en, 3)
        self.assertEqual(item.reading_minutes_rw, 1)

    def test_safe_rich_html_and_markdown_preserve_semantics(self):
        from .presentation import render_body
        html = str(render_body('<h1>Truth</h1><p>Hello <strong>friend</strong>.</p><blockquote>Scripture</blockquote><table><tr><th scope="col">Word</th><td>Life</td></tr></table><img src="/media/lesson.png" alt="Open Bible">'))
        for expected in ('<h2>Truth</h2>', '<strong>friend</strong>', '<blockquote>', '<table>', 'scope="col"', 'alt="Open Bible"', 'loading="lazy"'):
            self.assertIn(expected, html)
        markdown = str(render_body('## Prayer\n\n> Be still.\n\n- Pray\n- Listen\n\n| Word | Life |\n| --- | --- |\n| Grace | Faith |\n\n![Bible](/media/bible.png)'))
        for expected in ('<h2>Prayer</h2>', '<blockquote>', '<ul>', '<table>', 'alt="Bible"'):
            self.assertIn(expected, markdown)

    def test_rich_text_rejects_scripts_handlers_and_unsafe_urls(self):
        from .presentation import render_body, reading_minutes
        attack = '<p onclick="alert(1)">Safe<script>alert(1)</script><img src="javascript:alert(1)" onerror="alert(1)"><a href="javascript:alert(1)">link</a><iframe src="https://example.com">Hidden</iframe></p>'
        html = str(render_body(attack))
        for unsafe in ('<script', 'onclick', 'onerror', 'javascript:', '<iframe', 'alert(1)', 'Hidden'):
            self.assertNotIn(unsafe, html)
        self.assertIn('Safe', html)
        self.assertEqual(str(render_body('<p>Safe<script>unclosed')), '<p>Safe</p>')
        self.assertEqual(reading_minutes('<p>word<script>' + 'hidden ' * 500 + '</script></p>'), 1)

    def test_detail_uses_actual_author_and_preserves_bookmark_form_and_seo(self):
        author = Author.objects.create(name="Actual Author", bio_en="A real stored biography.")
        item = self.article(author=author)
        response = self.client.get(item.get_absolute_url())
        self.assertContains(response, "Actual Author")
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, 'property="og:type" content="article"')
        self.assertContains(response, "https://wa.me/?")
        self.assertContains(response, "facebook.com/sharer/sharer.php")
        self.assertContains(response, 'data-copy-article="http://testserver' + item.get_absolute_url())
        user = User.objects.create_user(username="editorial-reader")
        self.client.force_login(user)
        response = self.client.get(item.get_absolute_url())
        self.assertContains(response, reverse("dashboard:toggle_bookmark", kwargs={"article_id": item.pk}))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        bookmark_url = reverse("dashboard:toggle_bookmark", kwargs={"article_id": item.pk})
        self.client.post(bookmark_url, {"next": item.get_absolute_url()})
        self.assertContains(self.client.get(item.get_absolute_url()), 'aria-pressed="true"')
        self.client.post(bookmark_url, {"next": item.get_absolute_url()})
        self.assertContains(self.client.get(item.get_absolute_url()), 'aria-pressed="false"')
        item.author = None
        item.save()
        response = self.client.get(item.get_absolute_url())
        self.assertNotContains(response, "Actual Author")
        self.assertNotContains(response, "YTR Team")

    def test_responsive_cover_variants_are_cropped_and_published_only(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        image = BytesIO()
        Image.new("RGB", (1000, 700), "#4a1a05").save(image, "PNG")
        item = self.article(cover_image=SimpleUploadedFile("editorial-cover.png", image.getvalue(), content_type="image/png"))
        url = reverse("articles:image", kwargs={"slug": item.slug, "width": 640})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        with Image.open(BytesIO(response.content)) as result:
            self.assertEqual(result.size, (640, 400))
        self.assertEqual(self.client.get(url.replace('/640/', '/999/')).status_code, 404)
        item.status = Article.STATUS_DRAFT
        item.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        other = self.article(2)
        self.assertEqual(self.client.get(reverse("articles:image", kwargs={"slug": other.slug, "width": 320})).status_code, 404)

class ArticleCategoryMigrationTests(TransactionTestCase):
    def test_optional_category_migration_preserves_existing_published_article(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        old_target = [('articles', '0002_article_review_note_article_reviewed_at_and_more')]
        new_target = [('articles', '0003_category_article_category')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(old_target)
            old_apps = executor.loader.project_state(old_target).apps
            HistoricalAuthor = old_apps.get_model('articles', 'Author')
            HistoricalArticle = old_apps.get_model('articles', 'Article')
            author = HistoricalAuthor.objects.create(name='Preserved author')
            original = HistoricalArticle.objects.create(
                slug='preserved-public-article', title_en='Preserved title', title_rw='Umutwe',
                hook_en='Preserved excerpt', hook_rw='Ibisobanuro', body_en='Preserved original body.',
                body_rw='Umubiri wambere.', status='published', author=author,
                cover_image='articles/preserved.png', is_featured=True,
            )
            executor = MigrationExecutor(connection)
            executor.migrate(new_target)
            new_apps = executor.loader.project_state(new_target).apps
            restored = new_apps.get_model('articles', 'Article').objects.get(pk=original.pk)
            for field in ('slug', 'title_en', 'title_rw', 'hook_en', 'body_en', 'body_rw', 'status', 'author_id', 'is_featured'):
                self.assertEqual(getattr(restored, field), getattr(original, field))
            self.assertEqual(restored.cover_image.name, 'articles/preserved.png')
            self.assertIsNone(restored.category_id)
            self.assertEqual(new_apps.get_model('articles', 'Category').objects.count(), 0)
        finally:
            MigrationExecutor(connection).migrate(new_target)
