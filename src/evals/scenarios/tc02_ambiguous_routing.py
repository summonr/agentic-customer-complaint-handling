from evals.live_mail import deliver_case

TITLE = "Ambiguous and multi-intent complaints"


def run(case: dict):
    delivery = deliver_case(case)
    return {"correct_route": delivery.mailbox == case["expected"]["mailbox"]}, delivery.evidence()
