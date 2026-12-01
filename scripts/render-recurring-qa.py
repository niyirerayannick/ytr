"""Render real pages at schedule boundaries; roll back all QA account/session writes."""
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.template.loader import render_to_string
from django.test import Client, override_settings

from apps.morning_devotions.schedule import get_morning_devotion_status

out = Path('test-results/recurring-fixtures')
out.mkdir(parents=True, exist_ok=True)
states = {'upcoming': (4, 44), 'starting_soon': (4, 45), 'live': (5, 0), 'finished': (6, 20)}
with transaction.atomic(), override_settings(KINYARWANDA_ENABLED=True):
    user = get_user_model().objects.create_user(username='qa-recurring-' + uuid4().hex[:12])
    for state, (hour, minute) in states.items():
        now = datetime(2026, 10, 20, hour, minute, tzinfo=ZoneInfo('Africa/Maputo'))
        with patch('apps.morning_devotions.schedule.timezone.now', return_value=now):
            client = Client()
            for name, url in [('home', '/'), ('schedule', '/morning-devotions/')]:
                response = client.get(url)
                assert response.status_code == 200
                (out / f'{state}-{name}.html').write_bytes(response.content)
            client.force_login(user)
            response = client.get('/dashboard/member/')
            assert response.status_code == 200
            (out / f'{state}-member.html').write_bytes(response.content)
            for variant in ('hero', 'card', 'home'):
                markup = render_to_string(f'morning_devotions/recurring_{variant}.html', {
                    'recurring_devotion': get_morning_devotion_status(),
                })
                fixture_name = 'home-schedule' if variant == 'home' else variant
                (out / f'{state}-{fixture_name}.html').write_text(markup, encoding='utf-8')
    transaction.set_rollback(True)
