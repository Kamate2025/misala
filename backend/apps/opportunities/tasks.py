import hashlib
import json
from datetime import timedelta

from celery import shared_task
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from .feeds import FIXTURE_URL, adapter_for, entry_fields, read_entries
from .links import link_key
from .models import Category, FeedRecord, ImportRun, Opportunity, Source


@transaction.atomic
def request_import(source_id, scheduled=False):
    source = Source.objects.select_for_update().get(pk=source_id)
    if not adapter_for(source) or (scheduled and not source.schedule_enabled):
        raise ValidationError("Select an enabled source with a working adapter.")
    last = source.runs.first()
    if last and last.status in ("queued", "running"):
        return last
    interval = timedelta(hours=6) if scheduled else timedelta(minutes=5)
    if last and (scheduled or source.url != FIXTURE_URL) and last.requested_at > timezone.now() - interval:
        raise ValidationError("The source is cooling down before its next import.")
    return ImportRun.objects.create(source=source)


@shared_task(ignore_result=True)
def schedule_sources():
    for pk in Source.objects.filter(enabled=True, schedule_enabled=True, method="automated", kind="rss").values_list("pk", flat=True):
        try:
            request_import(pk, scheduled=True)
        except (ValidationError, Source.DoesNotExist):
            continue


@shared_task(ignore_result=True)
def dispatch_imports():
    now = timezone.now()
    with transaction.atomic():
        # A live worker holds the run row lock. Recover abandoned workers without overlapping them.
        abandoned = ImportRun.objects.select_for_update(skip_locked=True).filter(
            status="running", started_at__lt=now - timedelta(minutes=5))
        for run in abandoned:
            run.status, run.message, run.finished_at = "failed", "Import was interrupted. Run it again.", now
            run.save(update_fields=["status", "message", "finished_at"])
        due = Q(dispatched_at__isnull=True) | Q(dispatched_at__lt=now - timedelta(minutes=3))
        for run in ImportRun.objects.select_for_update(skip_locked=True).filter(due, status="queued").order_by("pk")[:20]:
            run.dispatched_at = now
            run.save(update_fields=["dispatched_at"])
            transaction.on_commit(lambda pk=run.pk: import_feed.delay(pk))


def ingest(source, entry):
    identifier, category, values = entry_fields(entry)
    identity = hashlib.sha256(identifier.encode()).hexdigest()
    mapped = Category.objects.filter(name__iexact=category).first() if category else None
    values["category_id"] = mapped.pk if mapped else source.default_category_id
    fingerprint = hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()
    record = FeedRecord.objects.filter(source=source, identity=identity).first()
    if record and record.fingerprint == fingerprint:
        return "skipped"

    key = link_key(values["application_url"])
    duplicate = None
    if key:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [int.from_bytes(bytes.fromhex(key[:16]), signed=True)])
        duplicate = Opportunity.objects.filter(official_key=key).order_by("pk").first()

    if record:
        item = Opportunity.objects.select_for_update().get(pk=record.opportunity_id)
        editable = (item.source_id == source.pk and item.import_managed and item.status in ("draft", "pending_review")
                    and (duplicate is None or duplicate.pk == item.pk)
                    and item.feed_records.order_by("pk").first().pk == record.pk)
        if editable:
            for name, value in values.items():
                setattr(item, name, value)
            item.save()
        record.fingerprint, record.announcement = fingerprint, values["announcement_url"]
        record.save(update_fields=["fingerprint", "announcement"])
        return "updated" if editable else "skipped"

    item = duplicate
    if item is None:
        item = Opportunity.objects.create(**values, source=source, import_managed=True)
        can_publish = (not source.review_required and item.publishable()
                       and (not item.deadline or item.deadline >= timezone.localdate()))
        item.moderate("publish" if can_publish else "submit", reviewer=None)
    FeedRecord.objects.create(source=source, identity=identity, external_id=identifier[:2000], opportunity=item,
                              announcement=values["announcement_url"], fingerprint=fingerprint)
    return "skipped" if duplicate else "new"


@shared_task(ignore_result=True, soft_time_limit=75, time_limit=90)
def import_feed(pk):
    if not ImportRun.objects.filter(pk=pk, status="queued").update(status="running", started_at=timezone.now()):
        return
    try:
        with transaction.atomic():
            run = ImportRun.objects.select_for_update().get(pk=pk)
            if run.status != "running":
                return
            source = Source.objects.select_for_update().get(pk=run.source_id)
            entries = read_entries(source)
            run.skipped = max(0, len(entries) - 250)
            for entry in entries[:250]:
                try:
                    with transaction.atomic():
                        outcome = ingest(source, entry)
                except (ValueError, ValidationError):
                    outcome = "failed"
                setattr(run, outcome, getattr(run, outcome) + 1)
            run.status = "completed"
            run.finished_at = timezone.now()
            run.save()
    except Exception:
        ImportRun.objects.filter(pk=pk, status="running").update(status="failed", failed=1, finished_at=timezone.now(),
            message="Import could not finish. Check the configured HTTPS feed, adapter and response limits.")
