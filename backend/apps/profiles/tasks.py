import json
import logging
import subprocess
import sys
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Document

logger = logging.getLogger(__name__)

@shared_task(ignore_result=True)
def dispatch_documents():
    # The database row is the work request. An interrupted dispatch is eligible again.
    due = Q(queued_at__isnull=True) | Q(queued_at__lt=timezone.now() - timedelta(minutes=3))
    with transaction.atomic():
        rows = Document.objects.select_for_update(skip_locked=True).filter(due, status="processing")[:12]
        for row in rows.only("id", "attempt"):
            row.queued_at = timezone.now()
            row.save(update_fields=["queued_at"])
            transaction.on_commit(lambda pk=str(row.pk), n=row.attempt: parse_document.delay(pk, n))


@shared_task(ignore_result=True)
def parse_document(pk, attempt):
    rows = Document.objects.filter(pk=pk, slot="candidate", status="processing", attempt=attempt)
    data = rows.values_list("format", "content").first()
    if not data:
        return
    try:
        result = subprocess.run(
            [sys.executable, "-m", "apps.profiles.extract", data[0]], input=bytes(data[1]),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25, check=False,
        )
        output = json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        rows.update(status="failed", failure_code="time_limit")
        return
    except (OSError, ValueError, TypeError):
        logger.exception("CV extraction could not start or return valid data.")
        rows.update(status="failed", failure_code="processing_error")
        return
    if result.returncode or not isinstance(output, dict) or not isinstance(output.get("fields"), dict):
        code = output.get("error") if isinstance(output, dict) else ""
        if code != "unreadable_document":
            code = "unreadable_document"
        rows.update(status="failed", failure_code=code)
        return
    if not isinstance(output.get("locators"), dict):
        rows.update(status="failed", failure_code="unreadable_document")
        return
    rows.update(status="ready", failure_code="", extracted=output["fields"], locators=output["locators"])
