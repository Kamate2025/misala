from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.opportunities.feeds import FIXTURE_URL
from apps.opportunities.models import Category, Source


class Command(BaseCommand):
    help = "Register the synthetic RSS walkthrough in the local Docker database."

    @transaction.atomic
    def handle(self, **options):
        if not settings.MISALA_LOCAL_TOOLS or settings.DATABASES["default"]["HOST"] != "db":
            raise CommandError("Available in the local MISALA stack only.")
        category, _ = Category.objects.get_or_create(name="Training")
        Source.objects.get_or_create(url=FIXTURE_URL, defaults={
            "name": "Local walkthrough feed", "kind": "rss", "method": "automated",
            "default_category": category, "review_required": True,
        })
        self.stdout.write("Local walkthrough feed is registered. Open Source registry to run it.")
