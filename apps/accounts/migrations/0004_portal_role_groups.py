from django.conf import settings
from django.db import migrations


GROUP_NAMES = (
    "User",
    "Author",
    "Editor",
    "Administrator",
    "Super Administrator",
)


def create_portal_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Profile = apps.get_model("accounts", "Profile")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    database = schema_editor.connection.alias

    groups = {
        name: Group.objects.using(database).get_or_create(name=name)[0]
        for name in GROUP_NAMES
    }

    users = User.objects.using(database).select_related("profile")
    for user in users.iterator(chunk_size=1000):
        assigned = [groups["User"]]
        try:
            profile = user.profile
        except Profile.DoesNotExist:
            profile = None
        if getattr(user, "is_superuser", False):
            assigned.extend((groups["Administrator"], groups["Super Administrator"]))
        elif profile and profile.role == "admin":
            assigned.append(groups["Administrator"])
        elif profile and profile.role == "author":
            assigned.append(groups["Author"])
        user.groups.add(*assigned)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_profile_full_name_profile_phone_number_and_more"),
        ("auth", "0012_alter_user_first_name_max_length"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(create_portal_groups, migrations.RunPython.noop),
    ]
