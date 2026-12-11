from django.db import models
from django.db.models import Q
from django.utils import timezone


class MatchRun(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        STALE = "stale", "Stale"

    profile = models.ForeignKey("profiles.Profile", on_delete=models.CASCADE, related_name="match_runs")
    profile_revision = models.PositiveIntegerField()
    opportunity_digest = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status, default=Status.QUEUED, db_index=True)
    result_count = models.PositiveIntegerField(default=0)
    message = models.CharField(max_length=240, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("profile", "profile_revision", "opportunity_digest"),
                name="unique_profile_match_snapshot",
            ),
        ]
        indexes = [models.Index(fields=("profile", "-requested_at"))]


class OpportunityKnowledge(models.Model):
    opportunity = models.OneToOneField(
        "opportunities.Opportunity", on_delete=models.CASCADE, related_name="matching_knowledge",
    )
    source_digest = models.CharField(max_length=64)
    analysis_version = models.CharField(max_length=40, default="")
    embedding_model = models.CharField(max_length=120)
    criteria = models.JSONField(default=dict)
    chunks = models.JSONField(default=list)
    semantic_vector = models.JSONField(default=list)
    prepared_at = models.DateTimeField(auto_now=True)


class Match(models.Model):
    class Eligibility(models.TextChoices):
        ELIGIBLE = "eligible", "Meets stated criteria"
        INELIGIBLE = "not_eligible", "Does not meet a stated criterion"
        UNKNOWN = "unknown", "More information needed"

    class Feedback(models.TextChoices):
        RELEVANT = "relevant", "Relevant"
        NOT_RELEVANT = "not_relevant", "Not relevant"
        APPLIED = "applied", "Applied"
        NOT_INTERESTED = "not_interested", "Not interested"

    run = models.ForeignKey(MatchRun, on_delete=models.CASCADE, related_name="matches")
    profile = models.ForeignKey("profiles.Profile", on_delete=models.CASCADE, related_name="matches")
    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.CASCADE, related_name="matches")
    relevance_score = models.PositiveSmallIntegerField()
    eligibility = models.CharField(max_length=16, choices=Eligibility, default=Eligibility.UNKNOWN)
    score_breakdown = models.JSONField(default=dict)
    requirements = models.JSONField(default=list)
    matched_requirements = models.JSONField(default=list)
    missing_requirements = models.JSONField(default=list)
    uncertain_requirements = models.JSONField(default=list)
    reasons = models.JSONField(default=list)
    algorithm_version = models.CharField(max_length=40)
    evaluated_at = models.DateTimeField(default=timezone.now)
    feedback = models.CharField(max_length=20, choices=Feedback, blank=True)
    feedback_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("run", "opportunity"), name="unique_match_per_run"),
            models.CheckConstraint(
                condition=Q(relevance_score__gte=0) & Q(relevance_score__lte=100),
                name="match_score_0_to_100",
            ),
        ]
        indexes = [
            models.Index(fields=("profile", "eligibility", "-relevance_score")),
            models.Index(fields=("run", "-relevance_score")),
        ]


class OpportunityExplanation(models.Model):
    match = models.OneToOneField(Match, on_delete=models.CASCADE, related_name="explanation_cache")
    profile_revision = models.PositiveIntegerField()
    opportunity_digest = models.CharField(max_length=64)
    retrieval_digest = models.CharField(max_length=64)
    generator_version = models.CharField(max_length=40)
    content = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
