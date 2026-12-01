from apps.accounts.models import Profile
from apps.accounts.roles import available_portals, has_portal_role

from . import services


def admin_notifications(request):
    """Needs-attention data for the admin top bar's notification bell.

    Scoped to admin dashboard pages only (not every page on the site) so the
    handful of `.count()` queries this runs don't fire on unrelated requests.
    Cheap enough to compute per-request rather than needing an HTMX round
    trip just to show a badge count.
    """
    if not (getattr(request, "resolver_match", None) and request.resolver_match.namespace == "dashboard"):
        return {}
    if not has_portal_role(request.user, Profile.ROLE_ADMIN):
        return {}
    items = services.needs_attention()
    return {
        "admin_notifications": items,
        "admin_notifications_count": sum(item["count"] for item in items),
        "quick_create_actions": services.quick_create_actions(),
    }


def portal_navigation(request):
    match = getattr(request, "resolver_match", None)
    user = getattr(request, "user", None)
    if (
        not getattr(user, "is_authenticated", False)
        or not match
        or match.namespace not in {"accounts", "dashboard"}
    ):
        return {}
    return {"portal_links": available_portals(user)}
