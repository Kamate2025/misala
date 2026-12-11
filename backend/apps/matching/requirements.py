import re

from apps.profiles.normalization import canonical_term

SKILLS = (
    "machine learning", "data science", "data analysis", "api development",
    "rest api", "javascript", "typescript", "postgresql", "python", "django",
    "react", "node.js", "html", "css", "sql", "java", "c++", "flask", "fastapi",
    "tensorflow", "pytorch", "git", "docker", "kubernetes", "aws", "communication",
)

EDUCATION_LEVELS = (
    ("doctorate", ("doctorate", "doctoral", "ph.d", "phd")),
    ("masters", ("master's", "masters", "master")),
    ("postgraduate", ("postgraduate",)),
    ("bachelors", ("bachelor's", "bachelors", "bachelor", "undergraduate degree")),
    ("diploma", ("diploma",)),
    ("certificate", ("certificate",)),
)

EDUCATION_RANK = {
    "secondary": 0,
    "certificate": 1,
    "diploma": 2,
    "bachelors": 3,
    "postgraduate": 4,
    "masters": 5,
    "doctorate": 6,
}

COUNTRY_NAMES = {
    "uganda", "kenya", "tanzania", "rwanda", "burundi", "south sudan",
    "ethiopia", "nigeria", "ghana", "malawi", "zambia", "united states",
    "united kingdom", "canada", "australia",
}

NATIONALITIES = {
    "ugandan": "Uganda", "kenyan": "Kenya", "tanzanian": "Tanzania",
    "rwandan": "Rwanda", "burundian": "Burundi", "nigerian": "Nigeria",
    "ghanaian": "Ghana", "malawian": "Malawi", "zambian": "Zambia",
    "ethiopian": "Ethiopia", "canadian": "Canada", "australian": "Australia",
}

MANDATORY = re.compile(
    r"\b(?:must|require(?:s|d)?|need(?:s|ed)?|mandatory|essential|minimum|at least)\b",
    re.I,
)
PREFERRED = re.compile(r"\b(?:preferred|desirable|advantage|bonus|nice to have)\b", re.I)
AGE_CONDITION = re.compile(
    r"\b(?:under|over)\s+\d{1,2}\b(?!\s*(?:years?|yrs?)\b)"
    r"|\baged?\s+\d{1,2}\b"
    r"|\bminimum age(?:\s+is)?\s+\d{1,2}\b"
    r"|\bat least\s+\d{1,2}\b(?!\s*(?:years?|yrs?)\b)"
    r"|\b\d{1,2}\s+years?\s+(?:old|of age|or older|or above)\b",
    re.I,
)


def _sentences(text):
    return [part.strip() for part in re.split(r"(?<=[.!?;])\s+|\n+", text) if part.strip()]


def _skill_mentions(text, section):
    found = {}
    for sentence in _sentences(text):
        lower = sentence.casefold()
        preferred = bool(PREFERRED.search(sentence))
        mandatory = bool(MANDATORY.search(sentence)) or section == "eligibility"
        mandatory = mandatory and not preferred
        for skill in SKILLS:
            pattern = rf"(?<![\w]){re.escape(skill)}(?![\w])"
            if re.search(pattern, lower):
                key = canonical_term(skill)
                item = found.setdefault(key, {
                    "name": skill,
                    "required": False,
                    "evidence": sentence[:500],
                    "source_section": section,
                })
                item["required"] = item["required"] or mandatory
    return found


def _education_level(sentence):
    lower = sentence.casefold().replace("’", "'")
    for level, phrases in EDUCATION_LEVELS:
        if any(phrase in lower for phrase in phrases):
            return level
    return ""


def _country_restriction(text):
    patterns = (
        r"\b(?:citizens?|nationals?|residents?)\s+of\s+([a-z][a-z -]{1,60})",
        r"\b(?:citizen|resident|national)\s+of\s+([a-z][a-z -]{1,60})",
        r"\bonly\s+(?:applicants?|candidates?)\s+from\s+([a-z][a-z -]{1,60})",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        country = re.split(r"[,.;:()]|\band\b", match.group(1), maxsplit=1, flags=re.I)[0].strip().casefold()
        if country in COUNTRY_NAMES:
            return country.title(), match.group(0)[:500]
    for nationality, country in NATIONALITIES.items():
        match = re.search(rf"\b{nationality}\s+(?:citizens?|nationals?|residents?)\b", text, re.I)
        if match:
            return country, match.group(0)[:500]
    return "", ""


def _location_restriction(text):
    match = re.search(
        r"\b(?:must|required to|only)\s+(?:be\s+)?(?:based|located|reside|live)\s+in\s+([a-z][a-z ,/-]{1,60})",
        text,
        re.I,
    )
    if not match:
        return "", ""
    location = re.split(r"[,.;:()]|\band\b|\bor\b", match.group(1), maxsplit=1, flags=re.I)[0].strip()
    return location, match.group(0)[:500]


def analyze_opportunity(opportunity):
    description = opportunity.description or ""
    eligibility = opportunity.eligibility or ""
    sections = (("eligibility", eligibility), ("description", description))
    skills = {}
    for section, text in sections:
        for key, mention in _skill_mentions(text, section).items():
            if key not in skills or mention["required"]:
                skills[key] = mention

    education_requirement = None
    experience_requirement = None
    for section, text in sections:
        for sentence in _sentences(text):
            mandatory = bool(MANDATORY.search(sentence)) or section == "eligibility"
            if PREFERRED.search(sentence):
                mandatory = False
            level = _education_level(sentence)
            if mandatory and level and education_requirement is None:
                education_requirement = {"level": level, "evidence": sentence[:500], "source_section": section}
            years = re.search(
                r"\b(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b[^.;]{0,100}\bexperience\b",
                sentence,
                re.I,
            )
            if mandatory and years and experience_requirement is None:
                experience_requirement = {
                    "years": float(years.group(1)),
                    "evidence": sentence[:500],
                    "source_section": section,
                }

    country, country_evidence = _country_restriction(eligibility)
    country_section = "eligibility"
    if not country:
        country, country_evidence = _country_restriction(description)
        country_section = "description"
    location, location_evidence = _location_restriction(eligibility)
    location_section = "eligibility"
    if not location:
        location, location_evidence = _location_restriction(description)
        location_section = "description"

    unknown = []
    for sentence in _sentences(eligibility):
        lower = sentence.casefold()
        has_age_requirement = bool(AGE_CONDITION.search(sentence)) or (
            "age" in lower and bool(re.search(r"\bat least\s+\d{1,2}\b", sentence, re.I))
        )
        if has_age_requirement:
            unknown.append({"kind": "age", "evidence": sentence[:500], "source_section": "eligibility"})
        if re.search(r"\b(?:women only|female applicants only|male applicants only)\b", sentence, re.I):
            unknown.append({"kind": "gender", "evidence": sentence[:500], "source_section": "eligibility"})
        if re.search(r"\b(?:academic knowledge|academic background|currently enrolled|current student)\b", sentence, re.I):
            unknown.append({
                "kind": "academic_background",
                "evidence": sentence[:500],
                "source_section": "eligibility",
            })
    return {
        "skills": list(skills.values()),
        "minimum_education": education_requirement,
        "minimum_experience": experience_requirement,
        "country": {
            "value": country, "evidence": country_evidence, "source_section": country_section,
        } if country else None,
        "location_restriction": {
            "value": location, "evidence": location_evidence, "source_section": location_section,
        } if location else None,
        "unknown": unknown,
        "has_eligibility_information": bool(eligibility.strip()),
    }


def profile_education_level(sections):
    levels = []
    for entry in sections.get("education", []):
        level = entry.get("level", "")
        if not level:
            level = _education_level(entry.get("title", ""))
        if level in EDUCATION_RANK:
            levels.append(level)
    return max(levels, key=EDUCATION_RANK.get) if levels else ""
