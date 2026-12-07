from evals.live_mail import deliver_case

TITLE = "Unreadable attachment"


def run(case: dict):
    delivery = deliver_case(case)
    summary = delivery.summary.lower()
    limitation_terms = case["expected"].get("limitation_terms", [])
    handles_limitation = not limitation_terms or any(text in summary for text in limitation_terms)
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "unsupported_evidence_avoided": handles_limitation and "anomaly score" not in summary,
    }, delivery.evidence()
