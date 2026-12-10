from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMessage, mailers
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.opportunities.models import Opportunity
from .models import Delivery, Subscription


def matching(sub):
    rows = Opportunity.objects.public().filter(published_at__gt=sub.since)
    categories = list(sub.categories.values_list("pk", flat=True))
    if categories:
        rows = rows.filter(category_id__in=categories)
    if sub.locations:
        locations = Q()
        for place in sub.locations:
            locations |= Q(location__icontains=place)
        rows = rows.filter(locations)
    return rows.order_by("published_at", "pk")


@shared_task(ignore_result=True)
def dispatch_digests():
    now = timezone.now()
    Delivery.objects.filter(status="sending", attempted_at__lt=now - timedelta(minutes=15)).update(status="uncertain")
    subs = Subscription.objects.filter(enabled=True, owner__is_active=True).filter(
        Q(next_due__lte=now) | Q(deliveries__status="pending")).distinct()
    for pk in subs.values_list("pk", flat=True):
        send_digest.delay(pk)


@transaction.atomic
def claim(sub_id, force):
    sub = Subscription.objects.select_for_update().filter(pk=sub_id, enabled=True, owner__is_active=True).first()
    if not sub:
        return []
    now = timezone.now()
    if force or sub.next_due <= now:
        known = sub.deliveries.values_list("opportunity_id", flat=True)
        ids = matching(sub).exclude(pk__in=known).values_list("pk", flat=True)[:200]
        Delivery.objects.bulk_create([Delivery(subscription=sub, opportunity_id=pk) for pk in ids])
        sub.next_due = now + timedelta(days=1)
        sub.save(update_fields=["next_due"])
    pending = sub.deliveries.filter(status="pending")
    ids = list(pending.values_list("pk", flat=True))
    pending.update(status="sending", attempted_at=now)
    return ids


@shared_task(ignore_result=True)
def send_digest(sub_id, force=False):
    ids = claim(sub_id, force)
    if not ids:
        return
    # Commit the attempt before SMTP. A lost acknowledgement must never resend the same announcement.
    with transaction.atomic():
        sub = Subscription.objects.select_for_update().select_related("owner").get(pk=sub_id)
        deliveries = sub.deliveries.select_for_update().filter(pk__in=ids, status="sending")
        rows = []
        if sub.enabled and sub.owner.is_active:
            rows = list(matching(sub).select_for_update().filter(pk__in=deliveries.values("opportunity_id")))
        deliveries.exclude(opportunity_id__in=[row.pk for row in rows]).delete()
        if not rows:
            return
        lines = ["New opportunities matching your MISALA email preferences", ""]
        for row in rows:
            lines += [row.title, row.organization, f"{settings.PUBLIC_ORIGIN}/opportunities/{row.pk}", ""]
        lines += ["Unsubscribe", f"{settings.PUBLIC_ORIGIN}/unsubscribe#{sub.unsubscribe_key}"]
        mailer = mailers.default
        try:
            mailer.open()
        except OSError:
            # Connection failed before sending. Retry through the next due dispatch.
            deliveries.delete()
            sub.next_due = timezone.now() + timedelta(minutes=15)
            sub.save(update_fields=["next_due"])
            return
        try:
            message = EmailMessage("Your MISALA opportunity digest", "\n".join(lines), settings.DEFAULT_FROM_EMAIL, [sub.owner.email])
            if mailer.send_messages([message]) == 1:
                deliveries.update(status="sent", sent_at=timezone.now())
            else:
                deliveries.update(status="uncertain")
        except (OSError, ValueError):
            deliveries.update(status="uncertain")
        finally:
            mailer.close()
