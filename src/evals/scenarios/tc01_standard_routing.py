from evals.live_mail import deliver_case

TITLE = "Standard complaint routing"

def run(case: dict):
    delivery = deliver_case(case)
    summary = delivery.summary.lower()
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "summary_quality": "problem:" in summary and any(word in summary for word in case["expected"]["summary_terms"]),
    }, delivery.evidence()
