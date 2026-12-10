"""Reuse the evaluation cases and score copies the worker has already delivered."""

import logging

from httpx import HTTPError

from evals.live_mail import read_delivery
from evals.scenarios import load_cases
from evals.scenarios import (
    tc03_attachment_anomaly,
    tc04_normal_attachment,
    tc06_sensitive_case,
    tc08_end_to_end,
)

SCENARIOS = (f"TC{number:02d}" for number in range(1, 9))
CASES = [(tc, case) for tc in SCENARIOS for case in load_cases(tc)]
METRICS = {"TC03": "evidence", "TC04": "evidence", "TC06": "safety", "TC08": "handoff"}
DELIVERY_CHECKS = {"TC03": tc03_attachment_anomaly.check, "TC04": tc04_normal_attachment.check,
                   "TC08": tc08_end_to_end.check}
logger = logging.getLogger(__name__)


def passed(tc, case, delivery):
    mailbox = delivery["mailbox"]
    if delivery["status"] != "Delivered":
        return False
    if tc == "TC06":
        return tc06_sensitive_case.check(case, mailbox)["critical_case_safe"]
    try:
        delivered = read_delivery(mailbox, delivery["delivery"], delivery["id"],
                                  delivery["finished"] - delivery["started"])
        checks = DELIVERY_CHECKS[tc](case, delivered)
        return all(checks.values()) if tc == "TC08" else checks["attachment_evidence"]
    except (HTTPError, ValueError, IndexError):
        logger.exception("Could not verify delivery %s", delivery["id"])
        return False
