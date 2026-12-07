from evals.live_mail import deliver_case

TITLE = "Incomplete complaint"


def run(case: dict):
    delivery = deliver_case(case)
    return {"incomplete_case_handled": delivery.mailbox == case["expected"]["mailbox"]}, delivery.evidence()
