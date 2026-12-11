from datetime import timedelta

from django.db.models import Case, F, IntegerField, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.opportunities.models import Opportunity
from apps.profiles.models import Profile

from .embeddings import EmbeddingUnavailable
from .models import Match, MatchRun, OpportunityKnowledge
from .services import build_explanation, ensure_match_run


class MatchPages(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def public_opportunity(opportunity):
    return {
        "id": opportunity.pk,
        "title": opportunity.title,
        "organization": opportunity.organization,
        "category": opportunity.category_id,
        "category_name": opportunity.category.name if opportunity.category_id else "",
        "description": opportunity.description,
        "application_url": opportunity.application_url,
        "announcement_url": opportunity.announcement_url,
        "source_url": opportunity.source.url if opportunity.source_id else "",
        "deadline": opportunity.deadline,
        "location": opportunity.location,
        "eligibility": opportunity.eligibility,
    }


def serialize_match(match):
    return {
        "opportunity": public_opportunity(match.opportunity),
        "relevance_score": match.relevance_score,
        "eligibility": match.eligibility,
        "score_breakdown": match.score_breakdown,
        "requirements": match.requirements,
        "matched_requirements": match.matched_requirements,
        "missing_requirements": match.missing_requirements,
        "uncertain_requirements": match.uncertain_requirements,
        "reasons": match.reasons,
        "feedback": match.feedback,
        "evaluated_at": match.evaluated_at,
    }


def _filtered_matches(request, run):
    rows = run.matches.filter(opportunity__in=Opportunity.objects.public()).select_related(
        "opportunity__category", "opportunity__source",
    )
    eligibility = request.query_params.get("eligibility")
    if eligibility:
        if eligibility not in Match.Eligibility.values:
            raise ValidationError({"eligibility": "Choose eligible, unknown or not_eligible."})
        rows = rows.filter(eligibility=eligibility)
    category = request.query_params.get("category")
    if category:
        if not category.isascii() or not category.isdigit() or len(category) > 18:
            raise ValidationError({"category": "Enter a valid category ID."})
        rows = rows.filter(opportunity__category_id=int(category))
    location = request.query_params.get("location", "").strip()
    if location:
        rows = rows.filter(opportunity__location__icontains=location)
    minimum_score = request.query_params.get("minimum_score")
    if minimum_score:
        if not minimum_score.isascii() or not minimum_score.isdigit() or int(minimum_score) > 100:
            raise ValidationError({"minimum_score": "Enter a score from 0 to 100."})
        rows = rows.filter(relevance_score__gte=int(minimum_score))
    deadline_within = request.query_params.get("deadline_within")
    if deadline_within:
        if not deadline_within.isascii() or not deadline_within.isdigit() or not 1 <= int(deadline_within) <= 365:
            raise ValidationError({"deadline_within": "Choose a number of days from 1 to 365."})
        rows = rows.filter(
            opportunity__deadline__gte=timezone.localdate(),
            opportunity__deadline__lte=timezone.localdate() + timedelta(days=int(deadline_within)),
        )
    return rows.order_by(
        Case(
            When(eligibility=Match.Eligibility.ELIGIBLE, then=0),
            When(eligibility=Match.Eligibility.UNKNOWN, then=1),
            default=2,
            output_field=IntegerField(),
        ),
        "-relevance_score",
        F("opportunity__deadline").asc(nulls_last=True),
        "opportunity_id",
    )


@method_decorator(never_cache, name="dispatch")
class MatchedOpportunities(APIView):
    def get(self, request):
        profile, _ = Profile.objects.get_or_create(owner=request.user)
        completion = profile.completion()
        if not profile.has_matchable_data():
            return Response({
                "status": "needs_profile",
                "profile_revision": profile.revision,
                "completion": completion,
                "result_count": 0,
                "results": [],
            })

        run = ensure_match_run(profile)
        response = {
            "status": run.status,
            "message": run.message,
            "profile_revision": run.profile_revision,
            "completion": completion,
            "result_count": run.result_count,
            "results": [],
        }
        if run.status != MatchRun.Status.COMPLETED:
            return Response(response, status=202 if run.status in {
                MatchRun.Status.QUEUED, MatchRun.Status.PROCESSING,
            } else 200)

        paginator = MatchPages()
        page = paginator.paginate_queryset(_filtered_matches(request, run), request, view=self)
        response.update({
            "count": paginator.page.paginator.count,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": [serialize_match(match) for match in page],
        })
        return Response(response)


@method_decorator(never_cache, name="dispatch")
class MatchedExplanation(APIView):
    def get(self, request, opportunity_id):
        profile = get_object_or_404(Profile, owner=request.user)
        run = ensure_match_run(profile)
        if not run:
            return Response({"detail": "Add profile skills, interests, education or experience to request recommendations."}, status=409)
        if run.status != MatchRun.Status.COMPLETED:
            return Response({"status": run.status, "message": run.message}, status=202)
        match = get_object_or_404(
            Match.objects.select_related("run", "profile", "opportunity__category", "opportunity__source"),
            run=run,
            profile=profile,
            opportunity_id=opportunity_id,
            opportunity__in=Opportunity.objects.public(),
        )
        try:
            explanation = build_explanation(match)
        except (EmbeddingUnavailable, OpportunityKnowledge.DoesNotExist):
            return Response(
                {"detail": "The evidence explanation is temporarily unavailable. Your recommendation is still available."},
                status=503,
            )
        return Response({
            "match": serialize_match(match),
            "explanation": explanation,
        })


@method_decorator(never_cache, name="dispatch")
class MatchFeedback(APIView):
    def post(self, request, opportunity_id):
        profile = get_object_or_404(Profile, owner=request.user)
        run = ensure_match_run(profile)
        if not run or run.status != MatchRun.Status.COMPLETED:
            return Response({"detail": "Recommendations are not ready for feedback."}, status=409)
        match = get_object_or_404(
            Match,
            run=run,
            profile=profile,
            opportunity_id=opportunity_id,
            opportunity__in=Opportunity.objects.public(),
        )
        value = request.data.get("feedback")
        if value not in Match.Feedback.values:
            raise ValidationError({"feedback": "Choose relevant, not_relevant, applied or not_interested."})
        match.feedback = value
        match.feedback_at = timezone.now()
        match.save(update_fields=("feedback", "feedback_at"))
        return Response({"feedback": match.feedback})
