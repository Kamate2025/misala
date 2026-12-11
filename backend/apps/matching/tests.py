from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.opportunities.models import Category, Opportunity
from apps.profiles.models import Profile

from .models import Match, MatchRun, OpportunityKnowledge
from .requirements import analyze_opportunity
from .services import (
    compute_match_run,
    current_opportunities,
    current_opportunity_digest,
    evaluate_opportunity,
    rank_matches,
)


class MatchingEvaluationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="john.test@example.test",
            password="Secure-test-password-2026",
            first_name="John",
            last_name="Test",
        )
        self.category = Category.objects.create(name="Software development")
        self.profile = Profile.objects.create(owner=self.user, revision=1, sections={
            "full_name": "John Test",
            "headline": "Software developer",
            "summary": "Builds web applications and works with databases and APIs.",
            "location": "Kampala, Uganda",
            "country": "Uganda",
            "skills": [
                {"name": "Python", "type": "technical"},
                {"name": "Django", "type": "technical"},
                {"name": "JavaScript", "type": "technical"},
                {"name": "Machine Learning", "type": "domain"},
            ],
            "education": [{
                "title": "Bachelor of Science",
                "field_of_study": "Computer Science",
                "level": "bachelors",
                "organization": "Example University",
            }],
            "experience": [{
                "title": "Software developer",
                "details": "Developed web applications and worked with databases and APIs.",
                "years": 2,
            }],
            "career_interests": ["Software engineering", "Data science", "Machine learning"],
        })

    def opportunity(self, title, description, eligibility="", deadline=None):
        return Opportunity.objects.create(
            title=title,
            organization="Development Test Organization",
            category=self.category,
            description=description,
            eligibility=eligibility,
            application_url="https://example.test/apply",
            location="Kampala, Uganda",
            deadline=deadline,
            status=Opportunity.Status.PUBLISHED,
        )

    def evaluate(self, opportunity):
        criteria = analyze_opportunity(opportunity)
        knowledge = OpportunityKnowledge(
            opportunity=opportunity,
            source_digest="b" * 64,
            embedding_model="test",
            criteria=criteria,
            semantic_vector=[1.0, 0.0],
        )
        return evaluate_opportunity(
            self.profile,
            opportunity,
            knowledge,
            profile_vector=[1.0, 0.0],
            interests_vector=[1.0, 0.0],
        )

    def test_explicit_skill_and_experience_requirements_are_satisfied(self):
        opportunity = self.opportunity(
            "Python developer",
            "Applicants must know Python and Django and have at least 2 years of software development experience.",
        )

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.ELIGIBLE)
        self.assertEqual(result["relevance_score"], 100)
        self.assertEqual({item["kind"] for item in result["matched_requirements"]}, {"skill", "experience"})

    def test_require_phrase_marks_a_description_skill_as_mandatory(self):
        opportunity = self.opportunity("Python developer", "The role requires Python.")

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.ELIGIBLE)
        self.assertEqual(result["matched_requirements"][0]["kind"], "skill")

    def test_education_failure_is_not_overridden_by_semantic_score(self):
        opportunity = self.opportunity(
            "Development scholarship",
            "A technology scholarship for software development.",
            "Applicants must hold a Master's degree.",
        )

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.INELIGIBLE)
        self.assertEqual(result["score_breakdown"]["factors"]["semantic"]["score"], 100)
        self.assertEqual(result["missing_requirements"][0]["kind"], "education")

    def test_unspecified_eligibility_remains_unknown(self):
        opportunity = self.opportunity("Technology opportunity", "A technology opportunity for developers.")

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.UNKNOWN)
        self.assertTrue(result["uncertain_requirements"])

    def test_explicit_location_restriction_is_evaluated(self):
        opportunity = self.opportunity(
            "Nairobi developer",
            "Applicants must be based in Nairobi.",
        )

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.INELIGIBLE)
        self.assertEqual(result["missing_requirements"][0]["kind"], "location")
        self.assertEqual(result["missing_requirements"][0]["source_section"], "description")

    def test_matching_location_and_country_restrictions_are_satisfied(self):
        location_opportunity = self.opportunity(
            "Kampala developer",
            "Applicants must be based in Kampala.",
        )
        country_opportunity = self.opportunity(
            "Uganda developer",
            "A software role.",
            "Ugandan citizens may apply.",
        )

        location_result = self.evaluate(location_opportunity)
        country_result = self.evaluate(country_opportunity)

        self.assertEqual(location_result["eligibility"], Match.Eligibility.ELIGIBLE)
        self.assertEqual(location_result["matched_requirements"][0]["kind"], "location")
        self.assertEqual(country_result["eligibility"], Match.Eligibility.ELIGIBLE)
        self.assertEqual(country_result["matched_requirements"][0]["kind"], "country")

    def test_age_screening_does_not_confuse_experience_years(self):
        experience = self.opportunity(
            "Python developer",
            "A role for software developers.",
            "Applicants must have at least 2 years of relevant software development experience.",
        )
        age = self.opportunity(
            "Age-restricted programme",
            "A training programme.",
            "Applicants must be at least 18 years old.",
        )
        senior_role = self.opportunity(
            "Senior developer",
            "A software engineering role.",
            "Applicants must have over 5 years of software development experience.",
        )

        experience_result = self.evaluate(experience)
        age_result = self.evaluate(age)
        senior_result = self.evaluate(senior_role)

        self.assertEqual(experience_result["eligibility"], Match.Eligibility.ELIGIBLE)
        self.assertFalse(experience_result["uncertain_requirements"])
        self.assertEqual(age_result["eligibility"], Match.Eligibility.UNKNOWN)
        self.assertEqual(age_result["uncertain_requirements"][0]["kind"], "age")
        self.assertEqual(senior_result["eligibility"], Match.Eligibility.INELIGIBLE)
        self.assertEqual(senior_result["missing_requirements"][0]["kind"], "experience")

    def test_location_restriction_is_unknown_without_profile_location(self):
        self.profile.sections = {"skills": [{"name": "Python"}]}
        self.profile.save(update_fields=("sections",))
        opportunity = self.opportunity(
            "Kampala developer",
            "Applicants must be based in Kampala.",
        )

        result = self.evaluate(opportunity)

        self.assertEqual(result["eligibility"], Match.Eligibility.UNKNOWN)
        self.assertEqual(result["uncertain_requirements"][0]["kind"], "location")

    def test_ineligible_results_rank_below_eligible_results(self):
        eligible = self.opportunity(
            "Python developer",
            "Applicants must know Python and Django and have 2 years of software development experience.",
        )
        ineligible = self.opportunity(
            "Master's scholarship",
            "A software scholarship.",
            "Applicants must hold a Master's degree.",
        )
        run = MatchRun.objects.create(
            profile=self.profile,
            profile_revision=self.profile.revision,
            opportunity_digest="a" * 64,
        )
        eligible_result = self.evaluate(eligible)
        ineligible_result = self.evaluate(ineligible)
        eligible_match = Match.objects.create(
            run=run, profile=self.profile, opportunity=eligible, algorithm_version="test",
            **eligible_result,
        )
        ineligible_match = Match.objects.create(
            run=run, profile=self.profile, opportunity=ineligible, algorithm_version="test",
            **ineligible_result,
        )

        self.assertEqual(rank_matches([ineligible_match, eligible_match]), [eligible_match, ineligible_match])

    def test_public_opportunity_scope_excludes_expired_and_unpublished_records(self):
        self.opportunity("Current listing", "Current opportunity.")
        expired = self.opportunity("Expired listing", "Expired opportunity.", deadline=date(2020, 1, 1))
        expired.status = Opportunity.Status.EXPIRED
        expired.save(update_fields=("status",))
        draft = self.opportunity("Draft listing", "Not public.")
        draft.status = Opportunity.Status.DRAFT
        draft.save(update_fields=("status",))

        self.assertEqual([item.title for item in current_opportunities()], ["Current listing"])

    def test_match_snapshot_changes_when_embedding_model_changes(self):
        digest = current_opportunity_digest()

        with override_settings(MATCH_EMBEDDING_MODEL="test/local-model"):
            self.assertNotEqual(current_opportunity_digest(), digest)


class MatchingPrivacyTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner.test@example.test",
            password="Secure-test-password-2026",
        )
        self.category = Category.objects.create(name="Privacy test category")
        self.profile = Profile.objects.create(owner=self.owner, revision=1, sections={
            "skills": [{"name": "Python"}],
        })
        self.listing = Opportunity.objects.create(
            title="Private match target",
            organization="Development Test Organization",
            category=self.category,
            description="Test opportunity.",
            application_url="https://example.test/privacy",
            status=Opportunity.Status.PUBLISHED,
        )

    def test_match_records_and_explanations_are_scoped_to_the_owner(self):
        other = User.objects.create_user(
            email="another.test@example.test",
            password="Secure-test-password-2026",
        )
        other_profile = Profile.objects.create(owner=other, revision=1, sections={
            "skills": [{"name": "Python"}],
        })
        digest = current_opportunity_digest()
        owner_run = MatchRun.objects.create(
            profile=self.profile,
            profile_revision=self.profile.revision,
            opportunity_digest=digest,
            status=MatchRun.Status.COMPLETED,
            result_count=1,
        )
        Match.objects.create(
            run=owner_run,
            profile=self.profile,
            opportunity=self.listing,
            relevance_score=50,
            algorithm_version="test",
        )
        MatchRun.objects.create(
            profile=other_profile,
            profile_revision=other_profile.revision,
            opportunity_digest=digest,
            status=MatchRun.Status.COMPLETED,
        )
        self.client.force_login(other)

        list_response = self.client.get("/api/matches/")
        detail_response = self.client.get(f"/api/matches/{self.listing.pk}/explanation/")
        feedback_response = self.client.post(
            f"/api/matches/{self.listing.pk}/feedback/",
            {"feedback": "relevant"},
            content_type="application/json",
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.json()["status"], MatchRun.Status.COMPLETED)
        self.assertEqual(list_response.json()["count"], 0)
        self.assertNotIn(self.listing.title, str(list_response.json()))
        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(feedback_response.status_code, 404)

    def test_match_api_requires_authentication(self):
        self.client.logout()

        response = self.client.get("/api/matches/")

        self.assertEqual(response.status_code, 403)

    def test_empty_public_catalogue_completes_without_embedding(self):
        self.listing.delete()
        run = MatchRun.objects.create(
            profile=self.profile,
            profile_revision=self.profile.revision,
            opportunity_digest=current_opportunity_digest(),
        )

        with patch("apps.matching.services.embed_texts") as embed:
            compute_match_run(run.pk)

        run.refresh_from_db()
        self.assertEqual(run.status, MatchRun.Status.COMPLETED)
        self.assertEqual(run.result_count, 0)
        embed.assert_not_called()
