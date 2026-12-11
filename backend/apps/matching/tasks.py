import logging

from celery import shared_task

from .models import MatchRun
from .services import compute_match_run

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def calculate_match_run(run_id):
    try:
        compute_match_run(run_id)
    except Exception:
        logger.exception("Matching run %s failed.", run_id)
        MatchRun.objects.filter(pk=run_id).update(
            status=MatchRun.Status.FAILED,
            message="Local matching could not be completed. Retry from Matched Opportunities.",
        )
