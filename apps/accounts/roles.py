from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from .models import Profile

USER_GROUP = "User"
AUTHOR_GROUP = "Author"
EDITOR_GROUP = "Editor"
ADMINISTRATOR_GROUP = "Administrator"
SUPER_ADMINISTRATOR_GROUP = "Super Administrator"

PORTAL_GROUPS = {
    Profile.ROLE_MEMBER: (USER_GROUP,),
    Profile.ROLE_AUTHOR: (AUTHOR_GROUP, EDITOR_GROUP),
    Profile.ROLE_ADMIN: (ADMINISTRATOR_GROUP, SUPER_ADMINISTRATOR_GROUP),
}

PORTAL_LINKS = (
    (Profile.ROLE_ADMIN, _("YTR Management"), "dashboard:admin"),
    (Profile.ROLE_AUTHOR, _("YTR Studio"), "dashboard:author"),
    (Profile.ROLE_MEMBER, _("My Spiritual Journey"), "dashboard:member"),
)


def has_portal_role(user, role):
    if not getattr(user, "is_authenticated", False):
        return False
    if role == Profile.ROLE_ADMIN and user.is_superuser:
        return True

    group_names = PORTAL_GROUPS.get(role, ())
    return bool(group_names and user.groups.filter(name__in=group_names).exists())


def available_portals(user):
    return [
        {"role": role, "label": label, "url": reverse(url_name)}
        for role, label, url_name in PORTAL_LINKS
        if has_portal_role(user, role)
    ]


def sync_profile_role_groups(user, previous_role, new_role):
    role_group = {
        Profile.ROLE_AUTHOR: AUTHOR_GROUP,
        Profile.ROLE_ADMIN: ADMINISTRATOR_GROUP,
    }
    previous_group = role_group.get(previous_role)
    new_group = role_group.get(new_role)
    if previous_group and previous_group != new_group:
        user.groups.remove(Group.objects.get(name=previous_group))
    if new_group and previous_group != new_group:
        user.groups.add(Group.objects.get(name=new_group))
