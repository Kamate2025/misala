from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from django.test import TestCase

from apps.accounts.models import User
from apps.matching.models import Match, MatchRun, OpportunityExplanation
from apps.opportunities.models import Category, Opportunity

from .extract import extract
from .models import Document, Profile, ProfileRevision
from .views import forget_document_evidence


class ProfileApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profile.test@example.test",
            password="Secure-test-password-2026",
        )
        self.category = Category.objects.create(name="Profile test category")
        self.client.force_login(self.user)

    def test_selected_opportunity_categories_enable_matching(self):
        profile = Profile.objects.create(owner=self.user)
        profile.categories.add(self.category)

        self.assertTrue(profile.has_matchable_data())

    def test_structured_profile_is_saved_and_completion_reflects_missing_cv(self):
        response = self.client.put(
            "/api/profile/",
            {
                "revision": 0,
                "categories": [self.category.pk],
                "sections": {
                    "full_name": "John Test",
                    "headline": "Junior software developer",
                    "location": "Kampala",
                    "country": "Uganda",
                    "summary": "Builds web applications and works with APIs.",
                    "skills": [
                        {"name": "Python", "type": "technical", "proficiency": "intermediate", "years": 2},
                        {"name": "python", "type": "technical"},
                    ],
                    "career_interests": ["Software engineering"],
                    "education": [{
                        "title": "Bachelor of Science",
                        "organization": "Example University",
                        "field_of_study": "Computer Science",
                        "level": "bachelors",
                    }],
                    "experience": [{
                        "title": "Developer",
                        "organization": "Example Studio",
                        "years": 2,
                    }],
                },
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data["sections"]["skills"]), 1)
        self.assertEqual(data["sections"]["skills"][0]["name"], "Python")
        self.assertEqual(data["completion"]["completed"], 6)
        self.assertEqual(data["completion"]["missing_sections"], [{"key": "cv", "label": "CV"}])
        self.assertFalse(data["complete"])
        self.assertTrue(data["eligible_for_matches"])

    def test_other_user_cannot_download_a_private_cv(self):
        profile = Profile.objects.create(owner=self.user)
        document = Document.objects.create(
            profile=profile,
            slot="candidate",
            format="pdf",
            content=b"%PDF-private-test-data",
        )
        other = User.objects.create_user(
            email="other.profile.test@example.test",
            password="Secure-test-password-2026",
        )
        self.client.force_login(other)

        response = self.client.get(f"/api/profile/documents/{document.pk}/")

        self.assertEqual(response.status_code, 404)

    def test_deleting_cv_evidence_invalidates_cached_explanations(self):
        profile = Profile.objects.create(owner=self.user, revision=1, sections={
            "skills": [{"name": "Python"}],
        })
        document = Document.objects.create(
            profile=profile,
            slot="active",
            format="pdf",
            content=b"%PDF-private-test-data",
        )
        ProfileRevision.objects.create(
            profile=profile,
            number=1,
            sections=profile.sections,
            origins={"skills": {"source": "reviewed_upload", "document": str(document.pk)}},
            categories=[],
        )
        opportunity = Opportunity.objects.create(
            title="Evidence cache test",
            organization="Test organization",
            description="Test listing.",
            application_url="https://example.test/evidence",
            status=Opportunity.Status.PUBLISHED,
        )
        run = MatchRun.objects.create(
            profile=profile,
            profile_revision=1,
            opportunity_digest="a" * 64,
        )
        match = Match.objects.create(
            run=run,
            profile=profile,
            opportunity=opportunity,
            relevance_score=50,
            algorithm_version="test",
        )
        cached = OpportunityExplanation.objects.create(
            match=match,
            profile_revision=1,
            opportunity_digest="b" * 64,
            retrieval_digest="c" * 64,
            generator_version="test",
        )

        forget_document_evidence(profile, document)

        revision = profile.revisions.get(number=1)
        self.assertEqual(revision.origins["skills"]["source"], "confirmed_profile")
        self.assertFalse(OpportunityExplanation.objects.filter(pk=cached.pk).exists())


class LocalCvExtractionTests(TestCase):
    def test_docx_headings_are_extracted_locally(self):
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            archive.writestr(
                "[Content_Types].xml",
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                "</Types>",
            )
            paragraphs = [
                "Professional Summary",
                "Software developer with web application experience.",
                "Skills",
                "Python, Django, PostgreSQL",
                "Education",
                "Bachelor of Science in Computer Science",
            ]
            body = "".join(
                f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
                for text in paragraphs
            )
            archive.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{body}</w:body></w:document>",
            )

        result = extract(buffer.getvalue(), "docx")

        self.assertIn("Software developer", result["fields"]["summary"])
        self.assertEqual(result["fields"]["skills"], ["Python", "Django", "PostgreSQL"])
        self.assertEqual(result["fields"]["education"][0]["title"], "Bachelor of Science in Computer Science")
