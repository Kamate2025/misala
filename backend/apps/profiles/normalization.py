import re
import unicodedata
from datetime import date

from rest_framework import serializers


SKILL_ALIASES = {
    "js": "javascript",
    "javascript programming": "javascript",
    "postgres": "postgresql",
    "postgres db": "postgresql",
    "py": "python",
    "ml": "machine learning",
}


def canonical_term(value):
    term = " ".join(unicodedata.normalize("NFKC", value).casefold().split())
    return SKILL_ALIASES.get(term, term)


def normalize_country(value):
    value = " ".join(unicodedata.normalize("NFKC", value).split())
    return value


def unique_terms(values):
    result = []
    seen = set()
    for value in values:
        key = canonical_term(value)
        if key and key not in seen:
            result.append(value.strip())
            seen.add(key)
    return result


def unique_entries(values):
    result = []
    seen = set()
    for value in values:
        key = (
            canonical_term(value.get("title", "")),
            canonical_term(value.get("organization", "")),
            canonical_term(value.get("dates", "")),
        )
        if key not in seen:
            result.append(value)
            seen.add(key)
    return result


def normalize_sections(sections):
    normalized = dict(sections)
    normalized["country"] = normalize_country(normalized.get("country", ""))
    for key in ("skills",):
        seen = set()
        unique = []
        for skill in normalized.get(key, []):
            entry = {"name": skill} if isinstance(skill, str) else dict(skill)
            entry["name"] = entry["name"].strip()
            identity = canonical_term(entry["name"])
            if identity and identity not in seen:
                unique.append(entry)
                seen.add(identity)
        normalized[key] = unique
    for key in ("interests", "career_interests", "languages", "achievements"):
        normalized[key] = unique_terms(normalized.get(key, []))
    for key in ("education", "experience", "certifications", "training", "projects", "volunteering"):
        normalized[key] = unique_entries(normalized.get(key, []))
    return normalized


class DateStringField(serializers.CharField):
    def __init__(self, **kwargs):
        super().__init__(max_length=10, allow_blank=True, default="", **kwargs)

    def to_internal_value(self, data):
        value = super().to_internal_value(data).strip()
        if not value:
            return ""
        if not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
            raise serializers.ValidationError("Use YYYY, YYYY-MM or YYYY-MM-DD.")
        try:
            date.fromisoformat(value if len(value) == 10 else value + "-01" if len(value) == 7 else value + "-01-01")
        except ValueError as exc:
            raise serializers.ValidationError("Enter a valid date.") from exc
        return value
