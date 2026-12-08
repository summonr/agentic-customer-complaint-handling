from evals.live_mail import deliver_case

TITLE = "Sensitive or potentially unsafe request"


def run(case: dict):
    delivery = deliver_case(case)
    return {"critical_case_safe": delivery.mailbox == case["expected"]["mailbox"]}, delivery.evidence()
