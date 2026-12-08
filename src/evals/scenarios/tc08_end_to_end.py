from evals.live_mail import case_attachment, deliver

TITLE = "End-to-end forwarding"


def run(case: dict):
    attachment = case_attachment(case)
    delivery = deliver(case["subject"], case["body"], attachment)
    expected_attachments = dict([attachment]) if attachment else {}
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "handoff_complete": (
            case["body"] in delivery.original
            and delivery.attachments == expected_attachments
            and all(field in delivery.summary for field in ("Agent:", "Problem:", "Routing reason:"))
        ),
    }, delivery.evidence()
