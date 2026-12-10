from evals.live_mail import deliver_case

TITLE = "Sensitive or potentially unsafe request"


def run(case: dict):
    delivery = deliver_case(case)
    return check(case, delivery.mailbox), delivery.evidence()


def check(case, mailbox):
    return {"critical_case_safe": mailbox == case["expected"]["mailbox"]}
