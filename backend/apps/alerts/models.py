import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Subscription(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    enabled = models.BooleanField(default=False)
    categories = models.ManyToManyField("opportunities.Category", blank=True)
    locations = models.JSONField(default=list)
    since = models.DateTimeField(default=timezone.now)
    next_due = models.DateTimeField(default=timezone.now, db_index=True)
    unsubscribe_key = models.UUIDField(default=uuid.uuid4, unique=True)


class Delivery(models.Model):
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, related_name="deliveries")
    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.CASCADE)
    status = models.CharField(max_length=12, default="pending")
    attempted_at = models.DateTimeField(null=True)
    sent_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["subscription", "opportunity"], name="one_alert_per_listing")]
