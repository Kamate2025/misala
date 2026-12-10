from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import RateWindow


def digest(namespace, value):
    return salted_hmac(namespace, value, algorithm="sha256").hexdigest()


def limited(request, scope, ip_limit, email=None, email_limit=None):
    # Both nginx entry points overwrite X-Real-IP. Gunicorn is private.
    ip = request.headers.get("X-Real-IP") or request.META["REMOTE_ADDR"]
    buckets = [(digest(scope + ":ip", ip), ip_limit)]
    if email:
        buckets.append((digest(scope + ":email", email), email_limit))
    now = timezone.now()
    expires = now + timedelta(minutes=15)
    RateWindow.objects.filter(expires_at__lte=now).delete()
    blocked = False
    with transaction.atomic():
        for key, limit in buckets:
            window, _ = RateWindow.objects.select_for_update().get_or_create(
                key=key, defaults={"expires_at": expires}
            )
            if window.count >= limit:
                blocked = True
            else:
                window.count += 1
                window.save(update_fields=["count"])
    return blocked
