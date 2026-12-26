import os

from django.core.management.base import BaseCommand

from accounts.models import User

TEST_USERS = [
    ("admin@krikbuzz.test", "Admin", "admin"),
    ("fan@krikbuzz.test", "Fan One", "fan"),
    ("fan2@krikbuzz.test", "Fan Two", "fan"),
]


class Command(BaseCommand):
    help = "Create test logins (safe to run many times). Password comes from SEED_PASSWORD."

    def handle(self, *args, **opts):
        password = os.environ.get("SEED_PASSWORD", "Krikbuzz@2026")
        for email, name, role in TEST_USERS:
            user, created = User.objects.get_or_create(email=email, defaults={"name": name, "role": role})
            user.name, user.role = name, role
            user.set_password(password)
            user.save()
            self.stdout.write(f"{'created' if created else 'updated'} {role}: {email}")
