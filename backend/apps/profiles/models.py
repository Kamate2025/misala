import uuid

from django.conf import settings
from django.db import models


class Profile(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    categories = models.ManyToManyField("opportunities.Category", blank=True)
    sections = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=0)

    def completion(self):
        sections = self.sections
        checks = (
            ("professional", "Professional details", bool(
                sections.get("full_name") or sections.get("headline") or sections.get("summary")
            )),
            ("location", "Location", bool(sections.get("location") or sections.get("country"))),
            ("education", "Education", bool(sections.get("education") or sections.get("no_education"))),
            ("experience", "Experience", bool(sections.get("experience") or sections.get("no_experience"))),
            ("skills", "Skills", bool(sections.get("skills"))),
            ("interests", "Career interests", bool(
                sections.get("career_interests") or sections.get("interests") or self.categories.exists()
            )),
            ("cv", "CV", self.documents.filter(slot="active").exists()),
        )
        completed = [label for _, label, is_complete in checks if is_complete]
        missing = [{"key": key, "label": label} for key, label, is_complete in checks if not is_complete]
        return {
            "completed": len(completed),
            "total": len(checks),
            "completed_sections": completed,
            "missing_sections": missing,
            "complete": not missing,
        }

    def is_complete(self):
        return self.completion()["complete"]

    def has_matchable_data(self):
        sections = self.sections
        return bool(
            sections.get("skills") or sections.get("career_interests") or sections.get("interests")
            or sections.get("headline") or sections.get("summary") or sections.get("education")
            or sections.get("experience") or self.categories.exists()
        )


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
    failure_code = models.CharField(max_length=40, blank=True)
    attempt = models.PositiveIntegerField(default=1)
    queued_at = models.DateTimeField(null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "slot"], name="unique_cv_slot")]
