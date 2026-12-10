from urllib.parse import urlsplit

from rest_framework import serializers

from .feeds import adapter_for
from .links import social_host
from .models import Category, ImportRun, Opportunity, Source, web_url


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name")


class RunSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportRun
        fields = ("id", "status", "requested_at", "started_at", "finished_at", "new", "updated", "skipped", "failed", "message")


class SourceSerializer(serializers.ModelSerializer):
    adapter = serializers.SerializerMethodField()
    last_run = serializers.SerializerMethodField()

    def get_adapter(self, obj):
        return adapter_for(obj)

    def get_last_run(self, obj):
        run = obj.runs.first()
        return RunSerializer(run).data if run else None

    class Meta:
        model = Source
        fields = ("id", "name", "url", "kind", "method", "enabled", "review_required",
                  "schedule_enabled", "default_category", "adapter", "last_run")
        extra_kwargs = {"url": {"validators": [web_url]}}

    def validate(self, attrs):
        def value(key, default=None):
            return attrs.get(key, getattr(self.instance, key, default))

        host = (urlsplit(value("url")).hostname or "").lower().rstrip(".")
        automated = value("method", Source.Method.MANUAL) == Source.Method.AUTOMATED
        if automated and (social_host(host) or value("kind") in (Source.Kind.FACEBOOK, Source.Kind.LINKEDIN)):
            raise serializers.ValidationError({"method": "Social sources require manual discovery."})
        if automated and value("kind") != Source.Kind.RSS:
            raise serializers.ValidationError({"method": "Only RSS and Atom have a live adapter."})
        candidate = Source(url=value("url"), kind=value("kind"), method=value("method"), enabled=True)
        try:
            usable = adapter_for(candidate)
        except ValueError:
            usable = ""
        if automated and not usable:
            raise serializers.ValidationError({"url": "Choose a supported HTTPS feed."})
        if value("schedule_enabled", False) and not usable:
            raise serializers.ValidationError({"schedule_enabled": "Scheduling requires a supported feed adapter."})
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
