import uuid

from django.conf import settings
from django.db import models


class Profile(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    categories = models.ManyToManyField("opportunities.Category", blank=True)
    sections = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=0)

    def is_complete(self):
        return bool(self.sections.get("country") and self.categories.exists()
                    and (self.sections.get("skills") or self.sections.get("interests")))


class ProfileRevision(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    sections = models.JSONField()
    origins = models.JSONField()
    categories = models.JSONField()
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "number"], name="unique_profile_revision")]


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(Profile, related_name="documents", on_delete=models.CASCADE)
    slot = models.CharField(max_length=12, default="candidate")
    status = models.CharField(max_length=16, default="processing")
    format = models.CharField(max_length=4)
    # Transactional private storage on the PostgreSQL volume. There is no media URL.
    content = models.BinaryField()
    extracted = models.JSONField(default=dict)
    locators = models.JSONField(default=dict)
    confirmed = models.JSONField(default=dict)
    attempt = models.PositiveIntegerField(default=1)
    queued_at = models.DateTimeField(null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "slot"], name="unique_cv_slot")]
