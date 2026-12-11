from django.urls import path

from .views import MatchedExplanation, MatchedOpportunities, MatchFeedback

urlpatterns = [
    path("matches/", MatchedOpportunities.as_view()),
    path("matches/<int:opportunity_id>/explanation/", MatchedExplanation.as_view()),
    path("matches/<int:opportunity_id>/feedback/", MatchFeedback.as_view()),
]
