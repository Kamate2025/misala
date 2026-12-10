from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.alerts.models import Subscription
from apps.alerts.tasks import send_digest


class Command(BaseCommand):
    help = "Queue the local daily digest immediately for one subscribed test account."

    def add_arguments(self, parser):
        parser.add_argument("--email")

    def handle(self, **options):
        if not (settings.MISALA_LOCAL_TOOLS and settings.DATABASES["default"]["HOST"] == "db"
                and settings.MAILERS["default"]["OPTIONS"]["host"] == "mail"):
            raise CommandError("Available only with the local database and mail inbox.")
        email = User.objects.normalize_email(options["email"] or input("Test account email: "))
        sub = Subscription.objects.filter(owner__email=email, enabled=True, owner__is_active=True).first()
        if not sub:
            raise CommandError("No active subscription for that account.")
        send_digest.delay(sub.pk, force=True)
        self.stdout.write("Digest queued. The inbox receives a message only if there are new matching listings.")
