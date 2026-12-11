from rest_framework import serializers

from apps.opportunities.models import Category

from .normalization import DateStringField


class Entry(serializers.Serializer):
    title = serializers.CharField(max_length=240)
    organization = serializers.CharField(max_length=240, allow_blank=True, default="")
    dates = serializers.CharField(max_length=100, allow_blank=True, default="")
    details = serializers.CharField(max_length=2000, allow_blank=True, default="")
    start_date = DateStringField()
    end_date = DateStringField()


class EducationEntry(Entry):
    field_of_study = serializers.CharField(max_length=160, allow_blank=True, default="")
    level = serializers.ChoiceField(
        choices=("", "secondary", "certificate", "diploma", "bachelors", "postgraduate", "masters", "doctorate", "other"),
        allow_blank=True,
        default="",
    )
    achievements = serializers.ListField(
        child=serializers.CharField(max_length=240), max_length=20, default=list,
    )


class ExperienceEntry(Entry):
    employment_type = serializers.ChoiceField(
        choices=("", "full_time", "part_time", "contract", "internship", "volunteer", "freelance", "other"),
        allow_blank=True,
        default="",
    )
    years = serializers.FloatField(min_value=0, max_value=80, allow_null=True, required=False, default=None)


class SkillEntry(serializers.Serializer):
    name = serializers.CharField(max_length=160)
    type = serializers.ChoiceField(
        choices=("technical", "soft", "language", "domain", "other"),
        default="technical",
    )
    proficiency = serializers.ChoiceField(
        choices=("unspecified", "beginner", "intermediate", "advanced", "expert"),
        default="unspecified",
    )
    years = serializers.FloatField(min_value=0, max_value=80, allow_null=True, required=False, default=None)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter a skill.")
        return value


class SkillField(serializers.Field):
    def to_internal_value(self, data):
        if isinstance(data, str):
            data = {"name": data}
        if not isinstance(data, dict):
            raise serializers.ValidationError("Each skill must be text or a skill object.")
        serializer = SkillEntry(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def to_representation(self, value):
        return value


def skills():
    return serializers.ListField(child=SkillField(), max_length=80, default=list)


def terms():
    return serializers.ListField(child=serializers.CharField(max_length=160), max_length=80, default=list)


class Sections(serializers.Serializer):
    full_name = serializers.CharField(max_length=240, allow_blank=True, default="")
    headline = serializers.CharField(max_length=240, allow_blank=True, default="")
    location = serializers.CharField(max_length=160, allow_blank=True, default="")
    country = serializers.CharField(max_length=100, allow_blank=True, default="")
    summary = serializers.CharField(max_length=4000, allow_blank=True, default="")
    skills = skills()
    interests = terms()
    career_interests = terms()
    languages = terms()
    education = EducationEntry(many=True, max_length=40, default=list)
    experience = ExperienceEntry(many=True, max_length=40, default=list)
    certifications = Entry(many=True, max_length=40, default=list)
    training = Entry(many=True, max_length=40, default=list)
    projects = Entry(many=True, max_length=40, default=list)
    volunteering = Entry(many=True, max_length=40, default=list)
    achievements = terms()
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
