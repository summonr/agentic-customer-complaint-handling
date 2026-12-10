from evals.live_mail import case_attachment, deliver_case

TITLE = "End-to-end forwarding"


def run(case: dict):
    delivery = deliver_case(case)
    return check(case, delivery), delivery.evidence()


def check(case, delivery):
    attachment = case_attachment(case)
    expected_attachments = dict([attachment]) if attachment else {}
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "handoff_complete": (
            case["body"] in delivery.original
            and delivery.attachments == expected_attachments
            and all(field in delivery.summary for field in ("Agent:", "Problem:", "Routing reason:"))
        ),
    }
