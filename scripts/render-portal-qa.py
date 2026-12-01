"""Render portal pages with temporary users in a disposable Django test DB."""
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connections
from django.test import Client
from django.test.runner import DiscoverRunner
from django.urls import reverse

from apps.accounts.models import Profile

root = Path("test-results/portal-fixtures")
root.mkdir(parents=True, exist_ok=True)
User = get_user_model()
original_counts = (User.objects.count(), Profile.objects.count())
original_database_name = connections["default"].settings_dict["NAME"]
runner = DiscoverRunner(verbosity=0, interactive=False)
database_config = runner.setup_databases()
routes = {}
try:
    user = User.objects.create_user("qa-portal-member", "member@example.test", "qa-password-123")
    user.groups.add(Group.objects.get(name="Author"))

    author = User.objects.create_user("qa-portal-author", "author@example.test", "qa-password-123")
    author.groups.add(Group.objects.get(name="Author"))

    administrator = User.objects.create_user("qa-portal-admin", "admin@example.test", "qa-password-123")
    administrator.groups.add(Group.objects.get(name="Administrator"))

    for label, account, route_names in (
        ("member", user, ("dashboard:member", "accounts:profile")),
        ("author", author, ("dashboard:author",)),
        ("admin", administrator, ("dashboard:admin",)),
    ):
        client = Client()
        client.force_login(account)
        for route_name in route_names:
            path = reverse(route_name)
            response = client.get(path)
            assert response.status_code == 200, (route_name, response.status_code)
            filename = f"{label}-{route_name.split(':')[1]}.html"
            (root / filename).write_bytes(response.content)
            routes[path] = filename
finally:
    runner.teardown_databases(database_config)
    connections["default"].settings_dict["NAME"] = original_database_name
    connections["default"].close()

assert (User.objects.count(), Profile.objects.count()) == original_counts, "Working user records changed"
(root / "manifest.json").write_text(json.dumps(routes, indent=2), encoding="utf-8")
print("Portal QA pages rendered in a disposable database; working user/profile counts unchanged.")
