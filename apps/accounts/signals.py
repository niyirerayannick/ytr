from django.conf import settings
from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile
from .roles import ADMINISTRATOR_GROUP, SUPER_ADMINISTRATOR_GROUP, USER_GROUP


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_profile(sender, instance, created, **kwargs):
    """Every User gets a Profile. Superusers (incl. `createsuperuser`) get role=admin."""
    if created:
        Profile.objects.get_or_create(
            user=instance,
            defaults={"role": Profile.ROLE_ADMIN if instance.is_superuser else Profile.ROLE_MEMBER},
        )
        groups = [Group.objects.get(name=USER_GROUP)]
        if instance.is_superuser:
            groups.extend([
                Group.objects.get(name=ADMINISTRATOR_GROUP),
                Group.objects.get(name=SUPER_ADMINISTRATOR_GROUP),
            ])
        instance.groups.add(*groups)
