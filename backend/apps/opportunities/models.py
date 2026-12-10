from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .links import link_key, social_host

web_url = URLValidator(schemes=["http", "https"])


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Source(models.Model):
    class Kind(models.TextChoices):
        WEBSITE = "website", "Official website"
        RSS = "rss", "RSS feed"
        API = "api", "Authorized API"
        FACEBOOK = "facebook", "Facebook"
        LINKEDIN = "linkedin", "LinkedIn"

    class Method(models.TextChoices):
        MANUAL = "manual", "Manual discovery"
        AUTOMATED = "automated", "Automated collection"

    name = models.CharField(max_length=180, unique=True)
    url = models.URLField(max_length=2000, validators=[web_url])
    kind = models.CharField(max_length=12, choices=Kind)
    method = models.CharField(max_length=12, choices=Method, default=Method.MANUAL)
    enabled = models.BooleanField(default=True)
    review_required = models.BooleanField(default=True)
    schedule_enabled = models.BooleanField(default=False)
    default_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.CheckConstraint(
            condition=~Q(kind__in=["facebook", "linkedin"]) | Q(method="manual"),
            name="social_sources_manual",
        )]

    def __str__(self):
        return self.name


class OpportunityQuerySet(models.QuerySet):
    def public(self):
        return self.filter(status=Opportunity.Status.PUBLISHED).filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        )


class Opportunity(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending_review", "Pending review"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"
        EXPIRED = "expired", "Expired"

    title = models.CharField(max_length=240)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, null=True, blank=True)
    organization = models.CharField(max_length=200)
    description = models.TextField()
    application_url = models.URLField(max_length=2000, validators=[web_url])
    announcement_url = models.URLField(max_length=2000, validators=[web_url], blank=True)
    source = models.ForeignKey(Source, null=True, blank=True, on_delete=models.PROTECT)
    deadline = models.DateField(null=True, blank=True)
    eligibility = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=16, choices=Status, default=Status.DRAFT, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    official_key = models.CharField(max_length=64, blank=True, db_index=True)
    import_managed = models.BooleanField(default=False)

    objects = OpportunityQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-pk"]
        permissions = [("manage_catalogue", "Manage MISALA opportunities, review and sources")]

    def save(self, *args, **kwargs):
        if kwargs.get("update_fields") is None or "application_url" in kwargs["update_fields"]:
            self.official_key = link_key(self.application_url)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "official_key"}
        return super().save(*args, **kwargs)

    def publishable(self):
        return all((self.title.strip(), self.category_id, self.organization.strip(), self.description.strip(), self.application_url))

    def transitions(self):
        status = self.Status
        transitions = {
            status.DRAFT: {"submit": status.PENDING},
            status.PENDING: {"approve": status.PUBLISHED, "reject": status.REJECTED, "revise": status.DRAFT},
            status.PUBLISHED: {"expire": status.EXPIRED, "revise": status.DRAFT},
            status.REJECTED: {"revise": status.DRAFT},
            status.EXPIRED: {"revise": status.DRAFT},
        }[self.status]
        if self.status == status.DRAFT and self.source_id and not self.source.review_required:
            transitions["publish"] = status.PUBLISHED
        return transitions

    def moderate(self, action, reviewer):
        target = self.transitions().get(action)
        if target is None:
            raise ValidationError("This action is unavailable for the current status.")
        if target in {self.Status.PENDING, self.Status.PUBLISHED} and self.source_id and not self.source.enabled:
            raise ValidationError("Enable the source or choose another before submitting or publishing.")
        if target == self.Status.PUBLISHED and self.deadline and self.deadline < timezone.localdate():
            raise ValidationError("The application deadline has passed.")
        if target == self.Status.PUBLISHED:
            if not self.publishable():
                raise ValidationError("Supply the title, category, organization, description and verified official application URL before publication.")
            if self.source_id and self.source.kind in (Source.Kind.FACEBOOK, Source.Kind.LINKEDIN):
                if (not self.announcement_url or self.official_key == link_key(self.announcement_url)
                        or social_host(urlsplit(self.application_url).hostname or "")):
                    raise ValidationError("Provide the social announcement and a separate official application destination.")
            self.published_at = timezone.now()
        if reviewer is not None:
            self.import_managed = False
        if action in {"approve", "reject", "publish"} and reviewer is not None:
            self.reviewed_by = reviewer
            self.reviewed_at = timezone.now()
        self.status = target
        self.save(update_fields=["status", "reviewed_by", "reviewed_at", "published_at", "import_managed"])

class ImportRun(models.Model):
    source = models.ForeignKey(Source, related_name="runs", on_delete=models.CASCADE)
    status = models.CharField(max_length=12, default="queued")
    requested_at = models.DateTimeField(auto_now_add=True)
    dispatched_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    new = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)
    message = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-pk"]
        constraints = [models.UniqueConstraint(fields=["source"], condition=Q(status__in=["queued", "running"]),
                                               name="one_current_import_per_source")]


class FeedRecord(models.Model):
    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    identity = models.CharField(max_length=64)
    external_id = models.TextField()
    announcement = models.URLField(max_length=2000, blank=True)
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name="feed_records")
    fingerprint = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "identity"], name="unique_feed_record")]
