from rest_framework import serializers

from apps.opportunities.models import Category


class Entry(serializers.Serializer):
    title = serializers.CharField(max_length=240)
    organization = serializers.CharField(max_length=240, allow_blank=True, default="")
    dates = serializers.CharField(max_length=100, allow_blank=True, default="")
    details = serializers.CharField(max_length=2000, allow_blank=True, default="")


def terms():
    return serializers.ListField(child=serializers.CharField(max_length=160), max_length=80, default=list)


class Sections(serializers.Serializer):
    country = serializers.CharField(max_length=100, allow_blank=True, default="")
    summary = serializers.CharField(max_length=4000, allow_blank=True, default="")
    skills = terms()
    interests = terms()
    languages = terms()
    education = Entry(many=True, max_length=40, default=list)
    experience = Entry(many=True, max_length=40, default=list)
    no_education = serializers.BooleanField(default=False)
    no_experience = serializers.BooleanField(default=False)

    def validate(self, data):
        for flag, entries in (("no_education", "education"), ("no_experience", "experience")):
            if data[flag] and data[entries]:
                raise serializers.ValidationError(f"Remove the {entries} entries or clear the corresponding checkbox.")
        return data


class ProfileInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    categories = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), many=True)
    sections = Sections()
    accepted = serializers.ListField(child=serializers.CharField(max_length=40), required=False, default=list)
