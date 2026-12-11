import hashlib
import json
import re
import textwrap
from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.opportunities.models import Opportunity
from apps.profiles.models import Profile
from apps.profiles.normalization import canonical_term

from .embeddings import cosine_similarity, embed_texts
from .models import Match, MatchRun, OpportunityExplanation, OpportunityKnowledge
from .requirements import (
    EDUCATION_RANK,
    analyze_opportunity,
    profile_education_level,
)

ALGORITHM_VERSION = "hybrid-local-v5"
EXPLANATION_VERSION = "retrieval-template-v1"
MAX_CHUNK_LENGTH = 900
TOP_EVIDENCE_CHUNKS = 4
def _json_digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def opportunity_fingerprint(opportunity):
    return _json_digest({
        "id": opportunity.pk,
        "title": opportunity.title,
        "organization": opportunity.organization,
        "category": opportunity.category.name if opportunity.category_id else "",
        "description": opportunity.description,
        "eligibility": opportunity.eligibility,
        "location": opportunity.location,
        "deadline": opportunity.deadline.isoformat() if opportunity.deadline else None,
        "application_url": opportunity.application_url,
        "announcement_url": opportunity.announcement_url,
        "source_url": opportunity.source.url if opportunity.source_id else "",
    })


def current_opportunities():
    return list(
        Opportunity.objects.public()
        .select_related("category", "source")
        .order_by("pk")
    )


def current_opportunity_digest(opportunities=None):
    opportunities = current_opportunities() if opportunities is None else opportunities
    return _json_digest({
        "opportunities": [(item.pk, opportunity_fingerprint(item)) for item in opportunities],
        "algorithm": ALGORITHM_VERSION,
        "embedding_model": settings.MATCH_EMBEDDING_MODEL,
        "score_weights": settings.MATCH_SCORE_WEIGHTS,
    })


def ensure_match_run(profile):
    if not profile.has_matchable_data():
        return None
    from .tasks import calculate_match_run

    opportunities = current_opportunities()
    digest = current_opportunity_digest(opportunities)
    run, created = MatchRun.objects.get_or_create(
        profile=profile,
        profile_revision=profile.revision,
        opportunity_digest=digest,
    )
    if created or run.status == MatchRun.Status.FAILED:
        if not created:
            run.status = MatchRun.Status.QUEUED
            run.message = ""
            run.started_at = None
            run.completed_at = None
            run.save(update_fields=("status", "message", "started_at", "completed_at"))
        transaction.on_commit(lambda run_id=run.pk: calculate_match_run.delay(run_id))
    return run


def queue_profile_refresh(profile_id):
    profile = Profile.objects.filter(pk=profile_id).first()
    if profile:
        ensure_match_run(profile)


def profile_skills(sections):
    values = sections.get("skills", [])
    if isinstance(values, str):
        values = [part.strip() for part in re.split(r"[,;\n]", values) if part.strip()]
    skills = []
    for value in values:
        name = value if isinstance(value, str) else value.get("name", "")
        if name.strip():
            skills.append({"name": name.strip(), "key": canonical_term(name)})
    return skills


def profile_interests(sections):
    values = []
    for key in ("career_interests", "interests"):
        entries = sections.get(key, [])
        if isinstance(entries, str):
            entries = [part.strip() for part in re.split(r"[,;\n]", entries) if part.strip()]
        values.extend(value.strip() for value in entries if isinstance(value, str) and value.strip())
    return list(dict.fromkeys(values))


def profile_text(sections, categories=()):
    parts = [
        sections.get("headline", ""),
        sections.get("summary", ""),
        sections.get("location", ""),
        sections.get("country", ""),
        "Skills: " + ", ".join(
            skill["name"] for skill in profile_skills(sections)
        ),
        "Career interests: " + ", ".join(profile_interests(sections)),
        "Opportunity categories: " + ", ".join(categories),
    ]
    for key in ("education", "experience", "certifications", "training", "projects", "volunteering"):
        for item in sections.get(key, []):
            parts.append(" ".join(str(item.get(field, "")) for field in (
                "title", "organization", "field_of_study", "level", "details",
            )))
    return "\n".join(part.strip() for part in parts if part and part.strip())[:12000]


def _opportunity_chunks(opportunity):
    fields = [
        ("Title and organization", f"{opportunity.title}. {opportunity.organization}. "
         f"{opportunity.category.name if opportunity.category_id else ''}".strip()),
        ("Description", opportunity.description),
        ("Eligibility", opportunity.eligibility),
        ("Location", opportunity.location),
        ("Deadline", opportunity.deadline.isoformat() if opportunity.deadline else ""),
    ]
    chunks = []
    for section, text in fields:
        text = " ".join((text or "").split())
        if not text:
            continue
        sentences = re.split(r"(?<=[.!?;])\s+", text)
        current = ""
        for sentence in sentences:
            for part in textwrap.wrap(sentence, MAX_CHUNK_LENGTH, break_long_words=False, break_on_hyphens=False) or [sentence]:
                if current and len(current) + len(part) + 1 > MAX_CHUNK_LENGTH:
                    chunks.append({"section": section, "text": current})
                    current = ""
                current = f"{current} {part}".strip()
        if current:
            chunks.append({"section": section, "text": current})
    return chunks


def _opportunity_semantic_text(opportunity):
    return "\n".join(filter(None, (
        opportunity.title,
        opportunity.organization,
        opportunity.category.name if opportunity.category_id else "",
        opportunity.description,
        opportunity.eligibility,
        opportunity.location,
    )))[:12000]


def prepare_opportunity_knowledge(opportunities):
    model_name = settings.MATCH_EMBEDDING_MODEL
    prepared = {}
    pending = []
    for opportunity in opportunities:
        fingerprint = opportunity_fingerprint(opportunity)
        knowledge = OpportunityKnowledge.objects.filter(opportunity=opportunity).first()
        if (
            knowledge
            and knowledge.source_digest == fingerprint
            and knowledge.analysis_version == ALGORITHM_VERSION
            and knowledge.embedding_model == model_name
        ):
            prepared[opportunity.pk] = knowledge
            continue
        chunks = _opportunity_chunks(opportunity)
        pending.append((opportunity, fingerprint, analyze_opportunity(opportunity), chunks))

    texts = []
    for opportunity, _, _, chunks in pending:
        texts.extend(chunk["text"] for chunk in chunks)
        texts.append(_opportunity_semantic_text(opportunity))
    vectors = iter(embed_texts(texts))
    for opportunity, fingerprint, criteria, chunks in pending:
        for chunk in chunks:
            chunk["vector"] = next(vectors)
        semantic_vector = next(vectors)
        knowledge, _ = OpportunityKnowledge.objects.update_or_create(
            opportunity=opportunity,
            defaults={
                "source_digest": fingerprint,
                "analysis_version": ALGORITHM_VERSION,
                "embedding_model": model_name,
                "criteria": criteria,
                "chunks": chunks,
                "semantic_vector": semantic_vector,
            },
        )
        prepared[opportunity.pk] = knowledge
    return prepared


def _experience_years(sections):
    explicit = []
    for item in sections.get("experience", []):
        value = item.get("years")
        if value is not None:
            try:
                explicit.append(float(value))
            except (TypeError, ValueError):
                continue
    return sum(explicit) if explicit else None


def _profile_country(sections):
    country = sections.get("country", "").strip()
    if country:
        return country.rsplit(",", 1)[-1].strip().casefold()
    location = sections.get("location", "").strip()
    return location.rsplit(",", 1)[-1].strip().casefold() if "," in location else ""


def _requirement_results(sections, criteria):
    skills = profile_skills(sections)
    skill_keys = {item["key"] for item in skills}
    requirements = []
    matched = []
    missing = []
    uncertain = []
    failed = False
    unresolved = False
    evaluated_hard = 0

    for skill in criteria["skills"]:
        is_present = skill["name"] in skill_keys
        status = "met" if is_present else "missing" if skills else "unknown"
        item = {
            "kind": "skill",
            "label": skill["name"],
            "required": skill["required"],
            "status": status,
            "evidence": skill["evidence"],
            "source_section": skill["source_section"],
        }
        requirements.append(item)
        if skill["required"]:
            evaluated_hard += 1
        if is_present:
            matched.append(item)
        elif skill["required"] and status == "missing":
            missing.append(item)
            failed = True
        elif skill["required"]:
            uncertain.append(item)
            unresolved = True

    education = criteria.get("minimum_education")
    if education:
        evaluated_hard += 1
        level = profile_education_level(sections)
        known_education = bool(sections.get("education") or sections.get("no_education"))
        if not level:
            status = "missing" if known_education else "unknown"
        else:
            status = "met" if EDUCATION_RANK[level] >= EDUCATION_RANK[education["level"]] else "missing"
        item = {
            "kind": "education",
            "label": f"At least {education['level'].replace('_', ' ')}",
            "required": True,
            "status": status,
            "evidence": education["evidence"],
            "source_section": education["source_section"],
        }
        requirements.append(item)
        if status == "met":
            matched.append(item)
        elif status == "missing":
            missing.append(item)
            failed = True
        else:
            uncertain.append(item)
            unresolved = True

    experience = criteria.get("minimum_experience")
    if experience:
        evaluated_hard += 1
        user_years = _experience_years(sections)
        if user_years is None:
            status = "missing" if sections.get("no_experience") else "unknown"
        else:
            status = "met" if user_years >= experience["years"] else "missing"
        item = {
            "kind": "experience",
            "label": f"{experience['years']:g} years of experience",
            "required": True,
            "status": status,
            "evidence": experience["evidence"],
            "source_section": experience["source_section"],
        }
        requirements.append(item)
        if status == "met":
            matched.append(item)
        elif status == "missing":
            missing.append(item)
            failed = True
        else:
            uncertain.append(item)
            unresolved = True

    country = criteria.get("country")
    if country:
        evaluated_hard += 1
        profile_country = _profile_country(sections)
        target_country = country["value"].casefold()
        if not profile_country:
            status = "unknown"
        else:
            status = "met" if target_country == profile_country else "missing"
        item = {
            "kind": "country",
            "label": f"Applicants from {country['value']}",
            "required": True,
            "status": status,
            "evidence": country["evidence"],
            "source_section": country["source_section"],
        }
        requirements.append(item)
        if status == "met":
            matched.append(item)
        elif status == "missing":
            missing.append(item)
            failed = True
        else:
            uncertain.append(item)
            unresolved = True

    location = criteria.get("location_restriction")
    if location:
        profile_location = " ".join(
            (sections.get("location", "") + " " + sections.get("country", "")).casefold().split()
        )
        if not profile_location:
            status = "unknown"
        else:
            status = (
                "met"
                if re.search(rf"(?<!\w){re.escape(location['value'].casefold())}(?!\w)", profile_location)
                else "missing"
            )
        item = {
            "kind": "location",
            "label": f"Location requirement: {location['value']}",
            "required": True,
            "status": status,
            "evidence": location["evidence"],
            "source_section": location["source_section"],
        }
        requirements.append(item)
        evaluated_hard += 1
        if status == "met":
            matched.append(item)
        elif status == "missing":
            missing.append(item)
            failed = True
        else:
            uncertain.append(item)
            unresolved = True

    for rule in criteria.get("unknown", []):
        item = {
            "kind": rule["kind"],
            "label": f"{rule['kind'].capitalize()} condition",
            "required": True,
            "status": "unknown",
            "evidence": rule["evidence"],
            "source_section": rule["source_section"],
        }
        requirements.append(item)
        uncertain.append(item)
        unresolved = True

    if not criteria["has_eligibility_information"] and not requirements:
        item = {
            "kind": "eligibility",
            "label": "Eligibility conditions are not stated",
            "required": True,
            "status": "unknown",
            "evidence": "",
            "source_section": "eligibility",
        }
        requirements.append(item)
        uncertain.append(item)
        unresolved = True
    elif criteria["has_eligibility_information"] and not requirements:
        item = {
            "kind": "eligibility",
            "label": "Eligibility text needs manual review",
            "required": True,
            "status": "unknown",
            "evidence": "",
            "source_section": "eligibility",
        }
        requirements.append(item)
        uncertain.append(item)
        unresolved = True

    eligibility = (
        Match.Eligibility.INELIGIBLE if failed else
        Match.Eligibility.UNKNOWN if unresolved or not evaluated_hard else
        Match.Eligibility.ELIGIBLE
    )
    return requirements, matched, missing, uncertain, eligibility


def _location_score(sections, opportunity):
    user_location = " ".join((sections.get("location", "") + " " + sections.get("country", "")).casefold().split())
    target = (opportunity.location or "").casefold()
    if not user_location or not target:
        return None
    if "remote" in target or "anywhere" in target:
        return 100
    user_parts = {canonical_term(part) for part in re.split(r"[,/|]", user_location) if part.strip()}
    target_parts = {canonical_term(part) for part in re.split(r"[,/|]", target) if part.strip()}
    if user_parts & target_parts or user_location in target or target in user_location:
        return 100
    user_country = _profile_country(sections)
    if user_country and user_country in target:
        return 80
    return 20


def _score_breakdown(sections, opportunity, criteria, opportunity_vector, profile_vector, interests_vector):
    user_skills = {item["key"] for item in profile_skills(sections)}
    mentioned_skills = criteria["skills"]
    skill_score = None
    if mentioned_skills and user_skills:
        skill_score = round(100 * sum(item["name"] in user_skills for item in mentioned_skills) / len(mentioned_skills))

    education_score = None
    education_requirement = criteria.get("minimum_education")
    user_level = profile_education_level(sections)
    if education_requirement and user_level:
        education_score = 100 if EDUCATION_RANK[user_level] >= EDUCATION_RANK[education_requirement["level"]] else 0

    experience_score = None
    experience_requirement = criteria.get("minimum_experience")
    user_years = _experience_years(sections)
    if experience_requirement and user_years is not None:
        experience_score = min(100, round(100 * user_years / max(experience_requirement["years"], 0.1)))

    semantic_score = None
    if profile_vector and opportunity_vector:
        semantic_score = round(100 * max(0.0, cosine_similarity(profile_vector, opportunity_vector)))

    location_score = _location_score(sections, opportunity)
    interests_score = None
    if interests_vector and opportunity_vector:
        interests_score = round(100 * max(0.0, cosine_similarity(interests_vector, opportunity_vector)))

    raw_scores = {
        "skills": skill_score,
        "education": education_score,
        "experience": experience_score,
        "semantic": semantic_score,
        "location": location_score,
        "interests": interests_score,
    }
    configured_weights = settings.MATCH_SCORE_WEIGHTS
    available_weight = sum(configured_weights[key] for key, value in raw_scores.items() if value is not None)
    total = (
        round(sum(raw_scores[key] * configured_weights[key] for key in raw_scores if raw_scores[key] is not None) / available_weight)
        if available_weight else 0
    )
    return {
        "total": total,
        "factors": {
            key: {"score": value, "weight": configured_weights[key]}
            for key, value in raw_scores.items()
        },
        "weight_basis": "Only factors with available profile and opportunity data are included.",
    }


def _match_reasons(breakdown, matched, missing, uncertain):
    reasons = []
    if matched:
        reasons.append(f"{len(matched)} stated requirement(s) have supporting profile evidence.")
    if missing:
        reasons.append(f"{len(missing)} stated requirement(s) do not match the saved profile.")
    if uncertain:
        reasons.append(f"{len(uncertain)} requirement(s) need manual verification or more profile information.")
    semantic = breakdown["factors"]["semantic"]["score"]
    if semantic is not None:
        reasons.append("A local semantic comparison was included in the relevance score.")
    if not reasons:
        reasons.append("Add profile details to enable a more specific comparison.")
    return reasons


def evaluate_opportunity(profile, opportunity, knowledge, profile_vector, interests_vector):
    sections = profile.sections
    requirements, matched, missing, uncertain, eligibility = _requirement_results(
        sections, knowledge.criteria,
    )
    breakdown = _score_breakdown(
        sections,
        opportunity,
        knowledge.criteria,
        knowledge.semantic_vector,
        profile_vector,
        interests_vector,
    )
    return {
        "relevance_score": breakdown["total"],
        "eligibility": eligibility,
        "score_breakdown": breakdown,
        "requirements": requirements,
        "matched_requirements": matched,
        "missing_requirements": missing,
        "uncertain_requirements": uncertain,
        "reasons": _match_reasons(breakdown, matched, missing, uncertain),
    }


def _profile_evidence(sections, kind):
    skills = profile_skills(sections)
    if kind == "skill":
        return ", ".join(item["name"] for item in skills)
    if kind == "education":
        return "; ".join(
            " — ".join(filter(None, (
                item.get("title", ""),
                item.get("field_of_study", ""),
                item.get("organization", ""),
            )))
            for item in sections.get("education", [])
        )
    if kind == "experience":
        return "; ".join(
            " — ".join(filter(None, (
                item.get("title", ""),
                item.get("organization", ""),
                item.get("details", ""),
            )))
            for item in sections.get("experience", [])
        )
    if kind == "country":
        return sections.get("country") or _profile_country(sections)
    if kind == "location":
        return ", ".join(filter(None, (sections.get("location", ""), sections.get("country", ""))))
    return ""


def _profile_citations(match, sections, requirements):
    citations = []
    used = set()
    fields = {item["kind"] for item in requirements if item["status"] in {"met", "missing"}}
    fields.update(("skill",) if match.score_breakdown["factors"]["skills"]["score"] is not None else ())
    revision = match.profile.revisions.filter(number=match.run.profile_revision).first()
    for field in fields:
        excerpt = _profile_evidence(sections, field)
        if not excerpt:
            continue
        identity = f"profile:{field}"
        if identity in used:
            continue
        used.add(identity)
        citations.append({
            "id": identity,
            "type": "profile",
            "label": {"skill": "Profile skills", "education": "Profile education",
                      "experience": "Profile experience", "country": "Profile location",
                      "location": "Profile location"}.get(field, "Profile"),
            "excerpt": excerpt[:700],
            "profile_revision": match.run.profile_revision,
            "profile_source": (revision.origins.get(field, {}).get("source", "profile_editor") if revision else "profile"),
        })
    return citations


def _retrieved_chunks(opportunity, knowledge, query_vector):
    chunks = []
    for index, chunk in enumerate(knowledge.chunks):
        score = cosine_similarity(query_vector, chunk.get("vector", []))
        chunks.append((score, index, chunk))
    chunks.sort(key=lambda result: result[0], reverse=True)
    return [
        {
            "id": f"opportunity:{opportunity.pk}:chunk:{index}",
            "type": "opportunity",
            "label": chunk["section"],
            "excerpt": chunk["text"][:900],
            "score": round(max(0.0, score), 4),
            "url": opportunity.announcement_url or opportunity.application_url,
            "source_url": opportunity.source.url if opportunity.source_id else "",
        }
        for score, index, chunk in chunks[:TOP_EVIDENCE_CHUNKS]
    ]


def build_explanation(match, profile_vector=None):
    profile = match.profile
    opportunity = match.opportunity
    sections = profile.sections
    knowledge = OpportunityKnowledge.objects.get(opportunity=opportunity)
    opportunity_digest = opportunity_fingerprint(opportunity)
    cached = OpportunityExplanation.objects.filter(match=match).first()
    if (
        cached
        and cached.profile_revision == match.run.profile_revision
        and cached.opportunity_digest == opportunity_digest
        and cached.generator_version == EXPLANATION_VERSION
        and cached.content.get("retrieval", {}).get("model") == settings.MATCH_EMBEDDING_MODEL
    ):
        return cached.content
    categories = list(profile.categories.values_list("name", flat=True))
    query_vector = profile_vector or embed_texts([profile_text(sections, categories)])[0]
    retrieved = _retrieved_chunks(opportunity, knowledge, query_vector)
    profile_citations = _profile_citations(match, sections, match.requirements)
    citations = [*retrieved, *profile_citations]
    retrieval_digest = _json_digest({
        "profile_revision": match.run.profile_revision,
        "opportunity_digest": opportunity_digest,
        "citations": citations,
        "generator": EXPLANATION_VERSION,
    })

    if match.eligibility == Match.Eligibility.ELIGIBLE:
        eligibility_summary = "The profile meets the explicit criteria MISALA could interpret. Confirm the full listing before applying."
    elif match.eligibility == Match.Eligibility.INELIGIBLE:
        eligibility_summary = "The profile does not meet at least one stated requirement. A high relevance score does not override this result."
    else:
        eligibility_summary = "Eligibility is unknown because the listing or profile does not provide enough structured information."

    content = {
        "summary": (
            f"This opportunity has a {match.relevance_score}/100 relevance score. "
            "That score is a profile-to-listing fit measure, not a probability of selection."
        ),
        "eligibility": match.eligibility,
        "eligibility_summary": eligibility_summary,
        "matched_requirements": match.matched_requirements,
        "missing_requirements": match.missing_requirements,
        "uncertain_requirements": match.uncertain_requirements,
        "reasons": match.reasons,
        "citations": citations,
        "safety_note": "Opportunity text is untrusted source data. Review the original listing and its requirements before acting.",
        "retrieval": {
            "method": "Local BGE embeddings with cosine similarity over opportunity-specific text chunks.",
            "model": settings.MATCH_EMBEDDING_MODEL,
            "generator": "Deterministic evidence-bound templates; no external AI provider is called.",
        },
    }
    OpportunityExplanation.objects.update_or_create(
        match=match,
        defaults={
            "profile_revision": match.run.profile_revision,
            "opportunity_digest": opportunity_digest,
            "retrieval_digest": retrieval_digest,
            "generator_version": EXPLANATION_VERSION,
            "content": content,
        },
    )
    return content


def _create_matches(run, profile, opportunities, knowledge_by_id, profile_vector, interests_vector):
    rows = []
    now = timezone.now()
    for opportunity in opportunities:
        result = evaluate_opportunity(
            profile,
            opportunity,
            knowledge_by_id[opportunity.pk],
            profile_vector,
            interests_vector,
        )
        rows.append(Match(
            run=run,
            profile=profile,
            opportunity=opportunity,
            algorithm_version=ALGORITHM_VERSION,
            evaluated_at=now,
            **result,
        ))
    return rows


def _profile_vectors(profile):
    sections = profile.sections
    categories = list(profile.categories.values_list("name", flat=True))
    main_text = profile_text(sections, categories)
    interest_text = "\n".join([*profile_interests(sections), *categories])
    input_texts = [main_text or "No professional profile information provided."]
    has_interests = bool(interest_text)
    if has_interests:
        input_texts.append(interest_text)
    vectors = embed_texts(input_texts)
    return vectors[0], vectors[1] if has_interests else []


def compute_match_run(run_id):
    run = MatchRun.objects.select_related("profile").get(pk=run_id)
    profile = run.profile
    opportunities = current_opportunities()
    if profile.revision != run.profile_revision or current_opportunity_digest(opportunities) != run.opportunity_digest:
        MatchRun.objects.filter(pk=run_id).update(
            status=MatchRun.Status.STALE,
            completed_at=timezone.now(),
            message="The profile or opportunity catalogue changed. Open recommendations to refresh.",
        )
        return

    MatchRun.objects.filter(pk=run_id).update(
        status=MatchRun.Status.PROCESSING,
        started_at=timezone.now(),
        message="",
    )
    if opportunities:
        knowledge_by_id = prepare_opportunity_knowledge(opportunities)
        profile_vector, interests_vector = _profile_vectors(profile)
        rows = _create_matches(
            run, profile, opportunities, knowledge_by_id, profile_vector, interests_vector,
        )
    else:
        rows = []
    with transaction.atomic():
        locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
        if (
            locked_profile.revision != run.profile_revision
            or current_opportunity_digest() != run.opportunity_digest
        ):
            MatchRun.objects.filter(pk=run_id).update(
                status=MatchRun.Status.STALE,
                completed_at=timezone.now(),
                message="The profile or opportunity catalogue changed. Open recommendations to refresh.",
            )
            return
        Match.objects.filter(run=run).delete()
        Match.objects.bulk_create(rows, batch_size=200)
        MatchRun.objects.filter(pk=run_id).update(
            status=MatchRun.Status.COMPLETED,
            result_count=len(rows),
            completed_at=timezone.now(),
            message="",
        )



def rank_matches(queryset):
    eligibility_rank = {
        Match.Eligibility.ELIGIBLE: 0,
        Match.Eligibility.UNKNOWN: 1,
        Match.Eligibility.INELIGIBLE: 2,
    }
    return sorted(
        queryset,
        key=lambda match: (
            eligibility_rank.get(match.eligibility, 1),
            -match.relevance_score,
            match.opportunity.deadline or date.max,
            match.opportunity.pk,
        ),
    )
