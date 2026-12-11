from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.opportunities.models import Category, Opportunity, Source

SOURCE_NAME = "Local matching walkthrough (development only)"
CATEGORY_NAME = "Local matching demo"
FIXTURES = (
    {
        "slug": "python-developer",
        "title": "[DEVELOPMENT TEST DATA] Python developer",
        "description": (
            "Applicants must know Python and Django and have at least 2 years of software "
            "development experience. Work includes building web applications and APIs with PostgreSQL."
        ),
        "eligibility": "Applicants must have at least 2 years of relevant software development experience.",
        "location": "Kampala, Uganda",
        "days": 30,
    },
    {
        "slug": "machine-learning-internship",
        "title": "[DEVELOPMENT TEST DATA] Machine learning internship",
        "description": (
            "This internship requires Python. Applicants can gain experience in machine learning, "
            "data science and statistics."
        ),
        "eligibility": "Applicants must be currently enrolled in a relevant academic programme.",
        "location": "Kampala, Uganda",
        "days": 45,
    },
    {
        "slug": "masters-scholarship",
        "title": "[DEVELOPMENT TEST DATA] Postgraduate technology scholarship",
        "description": "A development scholarship supporting advanced technology study.",
        "eligibility": "Applicants must hold a Master's degree in a relevant field.",
        "location": "Uganda",
        "days": 60,
    },
    {
        "slug": "frontend-developer",
        "title": "[DEVELOPMENT TEST DATA] Frontend developer",
        "description": (
            "Applicants must know React and have at least 5 years of frontend development experience. "
            "The team builds accessible user interfaces using JavaScript, HTML and CSS."
        ),
        "eligibility": "Applicants must have at least 5 years of frontend development experience.",
        "location": "Kampala, Uganda",
        "days": 35,
    },
    {
        "slug": "eligibility-not-stated",
        "title": "[DEVELOPMENT TEST DATA] Technology opportunity with unspecified eligibility",
        "description": "A technology and data opportunity for people interested in software and research.",
        "eligibility": "",
        "location": "",
        "days": 50,
    },
    {
        "slug": "expired-listing",
        "title": "[DEVELOPMENT TEST DATA] Expired software listing",
        "description": "An expired example opportunity for testing active recommendations.",
        "eligibility": "Python experience is useful.",
        "location": "Kampala, Uganda",
        "days": -1,
    },
)


class Command(BaseCommand):
    help = "Create or remove clearly marked local matching walkthrough listings."

    def add_arguments(self, parser):
        parser.add_argument("--cleanup", action="store_true")

    @transaction.atomic
    def handle(self, *args, cleanup=False, **options):
        if not settings.MISALA_LOCAL_TOOLS or settings.DATABASES["default"]["HOST"] != "db":
            raise CommandError("Available in the local MISALA stack only.")

        source = Source.objects.filter(name=SOURCE_NAME).first()
        if cleanup:
            if source:
                Opportunity.objects.filter(source=source, title__startswith="[DEVELOPMENT TEST DATA]").delete()
                if not Opportunity.objects.filter(source=source).exists():
                    source.delete()
            category = Category.objects.filter(name=CATEGORY_NAME).first()
            if category and not Opportunity.objects.filter(category=category).exists():
                category.delete()
            self.stdout.write("Local matching development fixtures removed.")
            return

        category, _ = Category.objects.get_or_create(name=CATEGORY_NAME)
        if not source:
            source = Source.objects.create(
                name=SOURCE_NAME,
                url="https://example.test/misala-local-matching-fixtures",
                kind=Source.Kind.WEBSITE,
                method=Source.Method.MANUAL,
                enabled=False,
                review_required=True,
            )
        for fixture in FIXTURES:
            Opportunity.objects.update_or_create(
                source=source,
                title=fixture["title"],
                defaults={
                    "organization": "Local development test organization",
                    "category": category,
                    "description": fixture["description"],
                    "eligibility": fixture["eligibility"],
                    "location": fixture["location"],
                    "deadline": timezone.localdate() + timedelta(days=fixture["days"]),
                    "application_url": f"https://example.test/misala-local-matching/{fixture['slug']}",
                    "announcement_url": "",
                    "status": Opportunity.Status.PUBLISHED,
                },
            )
        self.stdout.write(
            "Six [DEVELOPMENT TEST DATA] listings are available in this local database only."
        )
