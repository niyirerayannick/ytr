from io import BytesIO
from urllib.parse import urlencode

from PIL import Image, ImageOps
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.templatetags.static import static
from django.utils.html import strip_tags

from apps.core.pwa import mark_public_cacheable

from .models import Article, Category


def article_list(request):
    query = request.GET.get("q", "").strip()[:200]
    selected_category = request.GET.get("category", "").strip()[:160]
    categories = Category.objects.filter(articles__status=Article.STATUS_PUBLISHED).distinct()
    articles = Article.objects.filter(status=Article.STATUS_PUBLISHED).select_related("author", "category").order_by("-is_featured", "-published_at", "-pk")
    if selected_category:
        articles = articles.filter(category__slug=selected_category)
    if query:
        articles = articles.filter(
            Q(title_en__icontains=query) | Q(title_rw__icontains=query)
            | Q(hook_en__icontains=query) | Q(hook_rw__icontains=query)
            | Q(body_en__icontains=query) | Q(body_rw__icontains=query)
        )
    page = Paginator(articles, 9).get_page(request.GET.get("page"))
    items = list(page.object_list)
    featured = items.pop(0) if items and page.number == 1 and not query else None

    def page_url(number):
        return "?" + urlencode({**({"q": query} if query else {}), **({"category": selected_category} if selected_category else {}), "page": number})

    def category_url(slug):
        params = {**({"q": query} if query else {}), **({"category": slug} if slug else {})}
        return "?" + urlencode(params) if params else reverse("articles:list")

    pages = [
        {"number": number, "url": page_url(number), "current": number == page.number}
        if isinstance(number, int) else {"ellipsis": True}
        for number in page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1)
    ]
    return render(request, "articles/article_list.html", {
        "articles": items, "featured_article": featured, "page_obj": page, "query": query,
        "selected_category": selected_category,
        "category_links": [{"category": category, "url": category_url(category.slug), "active": category.slug == selected_category} for category in categories],
        "all_articles_url": category_url(""),
        "clear_search_url": "?" + urlencode({"category": selected_category}) if selected_category else reverse("articles:list"),
        "pagination": {
            "pages": pages,
            "previous_url": page_url(page.previous_page_number()) if page.has_previous() else "",
            "next_url": page_url(page.next_page_number()) if page.has_next() else "",
        },
    })


def article_detail(request, slug):
    article = get_object_or_404(Article.objects.select_related("author", "category"), slug=slug, status=Article.STATUS_PUBLISHED)
    is_bookmarked = (
        request.user.is_authenticated
        and article.bookmarked_by.filter(member=request.user).exists()
    )
    canonical = request.build_absolute_uri(article.get_absolute_url())
    image_url = request.build_absolute_uri(article.cover_image.url if article.cover_image else static("branding/social-default.png"))
    response = render(request, "articles/article_detail.html", {
        "article": article,
        "related_articles": article.related_articles().select_related("author", "category"),
        "is_bookmarked": is_bookmarked,
        "canonical_url": canonical,
        "og_image_url": image_url,
        "article_description": strip_tags(article.hook_en)[:300],
        "whatsapp_url": "https://wa.me/?" + urlencode({"text": article.title_en + "\n" + canonical}),
        "facebook_url": "https://www.facebook.com/sharer/sharer.php?" + urlencode({"u": canonical}),
    })
    return mark_public_cacheable(response, request)


def article_image(request, slug, width):
    """Responsive derivatives of existing covers; never write or replace source files."""
    if width not in (320, 640, 960, 1440):
        raise Http404
    article = get_object_or_404(Article, slug=slug, status=Article.STATUS_PUBLISHED)
    if not article.cover_image:
        raise Http404
    key = f"article-cover:v1:{article.pk}:{article.updated_at.isoformat()}:{article.cover_image.name}:{width}"
    data = cache.get(key)
    if data is None:
        try:
            with article.cover_image.open("rb") as source:
                with Image.open(source) as original:
                    image = ImageOps.exif_transpose(original)
                    target = width
                    image = ImageOps.fit(image, (target, max(1, round(target * 10 / 16))), method=Image.Resampling.LANCZOS)
                    if image.mode not in ("RGB", "RGBA"):
                        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
                    buffer = BytesIO()
                    image.save(buffer, "WEBP", quality=84)
                    data = buffer.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError):
            raise Http404
        cache.set(key, data, 60 * 60 * 24)
    response = HttpResponse(data, content_type="image/webp")
    response["Cache-Control"] = "public, max-age=86400"
    return response
