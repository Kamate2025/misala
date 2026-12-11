from pathlib import Path

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .extract import LIMIT, check_container
from .models import Document, Profile, ProfileRevision
from .normalization import normalize_sections
from .sections import ProfileInput


def profile_for(user, lock=False):
    rows = Profile.objects.select_for_update() if lock else Profile.objects
    return rows.get_or_create(owner=user)[0]


def snapshot(profile):
    docs = list(profile.documents.defer("content"))
    active = next((d for d in docs if d.slot == "active"), None)
    candidate = next((d for d in docs if d.slot == "candidate"), None)

    def metadata(doc):
        if not doc:
            return None
        return {"id": doc.pk, "format": doc.format, "status": doc.status, "uploaded_at": doc.uploaded_at,
                "failure_code": doc.failure_code,
                "fields": doc.extracted if doc.slot == "candidate" else {},
                "locators": doc.locators if doc.slot == "candidate" else {}}

    completion = profile.completion()
    revision = profile.revisions.filter(number=profile.revision).first()
    return {"revision": profile.revision, "sections": profile.sections,
            "categories": list(profile.categories.values_list("id", flat=True)),
            "completion": completion, "complete": completion["complete"], "has_active_cv": bool(active),
            "eligible_for_matches": profile.has_matchable_data(),
            "evidence": revision.origins if revision else {},
            "active": metadata(active), "candidate": metadata(candidate)}


def save_revision(profile, data, document=None):
    sections = normalize_sections(data["sections"])
    previous = profile.revisions.filter(number=profile.revision).first()
    origins = dict(previous.origins) if previous else {}
    accepted = set(data.get("accepted", []))
    if document:
        if not accepted or any(k not in document.extracted or not sections.get(k) for k in accepted):
            raise ValidationError("Review and accept at least one non-empty extracted section.")
        document.confirmed = {k: sections[k] for k in accepted}
    for key, value in sections.items():
        if document and key in accepted and value != profile.sections.get(key):
            origins[key] = {"source": "reviewed_upload", "document": str(document.pk),
                            "locations": document.locators.get(key, []), "version": profile.revision + 1}
        elif key not in origins or value != profile.sections.get(key):
            origins[key] = {"source": "profile_editor", "version": profile.revision + 1}
    origins["categories"] = {"source": "profile_editor", "version": profile.revision + 1}
    profile.sections = sections
    profile.revision += 1
    profile.save(update_fields=["sections", "revision"])
    profile.categories.set(data["categories"])
    ProfileRevision.objects.create(profile=profile, number=profile.revision, sections=sections, origins=origins,
                                  categories=[{"id": c.pk, "name": c.name} for c in data["categories"]])
    profile_id = profile.pk
    transaction.on_commit(lambda: schedule_profile_matching(profile_id))


def schedule_profile_matching(profile_id):
    from apps.matching.services import queue_profile_refresh

    queue_profile_refresh(profile_id)


def forget_document_evidence(profile, document):
    evidence = str(document.pk)
    evidence_changed = False
    for revision in profile.revisions.all():
        origins = dict(revision.origins)
        changed = False
        for key, origin in origins.items():
            if origin.get("document") == evidence:
                origins[key] = {"source": "confirmed_profile", "version": revision.number}
                changed = True
        if changed:
            revision.origins = origins
            revision.save(update_fields=["origins"])
            evidence_changed = True
    if evidence_changed:
        from apps.matching.models import OpportunityExplanation

        OpportunityExplanation.objects.filter(match__profile=profile).delete()


@method_decorator(never_cache, name="dispatch")
class MyProfile(APIView):
    def get(self, request):
        return Response(snapshot(profile_for(request.user)))

    @transaction.atomic
    def put(self, request):
        profile = profile_for(request.user, lock=True)
        form = ProfileInput(data=request.data)
        form.is_valid(raise_exception=True)
        if profile.revision != form.validated_data["revision"]:
            return Response({"detail": "Your profile changed in another tab. Reload before saving."}, status=409)
        save_revision(profile, form.validated_data)
        return Response(snapshot(profile))


class Upload(APIView):
    @transaction.atomic
    def post(self, request):
        upload = request.FILES.get("file")
        if not upload or not 0 < upload.size <= LIMIT:
            raise ValidationError("Choose a PDF or DOCX file up to 8 MiB, or use Create a CV.")
        kind = Path(upload.name).suffix.lower().lstrip(".")
        contents = upload.read(LIMIT + 1)
        try:
            valid = len(contents) <= LIMIT and check_container(contents, kind)
        except Exception:
            valid = False
        if not valid:
            raise ValidationError("The file is not a supported PDF or DOCX. Use Create a CV for manual entry.")
        profile = profile_for(request.user, lock=True)
        profile.documents.filter(slot="candidate").delete()
        doc = Document.objects.create(profile=profile, content=contents, format=kind)
        return Response({"id": doc.pk, "status": doc.status}, status=202)


@method_decorator(never_cache, name="dispatch")
class MyDocument(APIView):
    def get(self, request, pk):
        doc = get_object_or_404(Document, pk=pk, profile__owner=request.user)
        response = HttpResponse(bytes(doc.content), content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="misala-cv.{doc.format}"'
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @transaction.atomic
    def delete(self, request, pk):
        profile = profile_for(request.user, lock=True)
        doc = get_object_or_404(profile.documents.defer("content"), pk=pk)
        forget_document_evidence(profile, doc)
        doc.delete()
        return Response(status=204)

    @transaction.atomic
    def post(self, request, pk):
        profile = profile_for(request.user, lock=True)
        doc = get_object_or_404(profile.documents.defer("content"), pk=pk, slot="candidate")
        if request.data.get("action") == "retry" and doc.status == "failed":
            doc.attempt += 1
            doc.queued_at = None
            doc.status = "processing"
            doc.failure_code = ""
            doc.save(update_fields=["attempt", "queued_at", "status", "failure_code"])
            return Response(status=202)
        if request.data.get("action") != "confirm" or doc.status != "ready":
            raise ValidationError("This CV is not ready for confirmation.")
        form = ProfileInput(data=request.data)
        form.is_valid(raise_exception=True)
        if profile.revision != form.validated_data["revision"]:
            return Response({"detail": "Your profile changed. Reload and review the latest version."}, status=409)
        save_revision(profile, form.validated_data, doc)
        active = profile.documents.filter(slot="active").first()
        if active:
            forget_document_evidence(profile, active)
            active.delete()
        doc.slot, doc.status = "active", "confirmed"
        doc.save(update_fields=["slot", "status", "confirmed"])
        return Response(snapshot(profile))
