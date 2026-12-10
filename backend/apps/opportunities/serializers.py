from urllib.parse import urlsplit

from rest_framework import serializers

from .models import Category, Opportunity, Source, web_url


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name")


class SourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Source
        fields = ("id", "name", "url", "kind", "method", "enabled", "review_required")
        extra_kwargs = {"url": {"validators": [web_url]}}

    def validate(self, attrs):
        def value(key, default=None):
            return attrs.get(key, getattr(self.instance, key, default))

        host = (urlsplit(value("url")).hostname or "").lower().rstrip(".")
        social_hosts = ("facebook.com", "fb.com", "fb.me", "linkedin.com", "lnkd.in")
        social = value("kind") in (Source.Kind.FACEBOOK, Source.Kind.LINKEDIN) or any(
            host == domain or host.endswith("." + domain) for domain in social_hosts
        )
        if social and value("method", Source.Method.MANUAL) != Source.Method.MANUAL:
            raise serializers.ValidationError({"method": "Social sources require manual discovery."})
        return attrs


class PublicOpportunitySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Opportunity
        fields = ("id", "title", "category", "category_name", "organization", "description",
                  "application_url", "announcement_url", "deadline", "eligibility", "location")
        extra_kwargs = {
            "application_url": {"validators": [web_url]},
            "announcement_url": {"validators": [web_url]},
        }


class EditorialSerializer(PublicOpportunitySerializer):
    actions = serializers.SerializerMethodField()
    reviewer = serializers.CharField(source="reviewed_by.email", read_only=True, default=None)

    class Meta(PublicOpportunitySerializer.Meta):
        fields = PublicOpportunitySerializer.Meta.fields + (
            "source", "status", "reviewer", "reviewed_at", "actions",
        )
        read_only_fields = ("status", "reviewed_at")

    def get_actions(self, obj):
        return list(obj.transitions())

    def validate_source(self, value):
        if value and not value.enabled:
            raise serializers.ValidationError("Choose an enabled source.")
        return value
