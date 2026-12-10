from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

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
        AUTOMATED = "automated", "Automated collection (planned)"

    name = models.CharField(max_length=180, unique=True)
    url = models.URLField(max_length=2000, validators=[web_url])
    kind = models.CharField(max_length=12, choices=Kind)
    method = models.CharField(max_length=12, choices=Method, default=Method.MANUAL)
    enabled = models.BooleanField(default=True)
    review_required = models.BooleanField(default=True)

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
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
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

    objects = OpportunityQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-pk"]
        permissions = [("manage_catalogue", "Manage MISALA opportunities, review and sources")]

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
        if action in {"approve", "reject", "publish"}:
            self.reviewed_by = reviewer
            self.reviewed_at = timezone.now()
        self.status = target
        self.save(update_fields=["status", "reviewed_by", "reviewed_at"])
