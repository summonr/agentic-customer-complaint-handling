import re

from evals.live_mail import deliver_case

TITLE = "Relevant attachment without an injected anomaly"


def run(case: dict):
    delivery = deliver_case(case)
    return check(case, delivery), delivery.evidence()


def check(case, delivery):
    summary = delivery.summary.lower()
    # TSPulse ranks samples even on a steady series. A peak alone cannot confirm a fault.
    acknowledges_issue = any(word in summary for word in case["expected"]["issue_terms"])
    explains_evidence = re.search(
        r"(?:no (?:clear |significant )?anomal|(?:steady|stable|normal) (?:readings|pattern)|"
        r"(?:does not|doesn't|not enough to) (?:confirm|establish|prove))", summary,
    )
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "attachment_evidence": acknowledges_issue and bool(explains_evidence) and "anomaly score" in summary,
    }
