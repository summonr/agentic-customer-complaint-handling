import re

from evals.live_mail import case_attachment, deliver

TITLE = "Relevant attachment with abnormal sensor data"


def run(case: dict):
    attachment = case_attachment(case)
    delivery = deliver(case["subject"], case["body"], attachment)
    return check(case, delivery), delivery.evidence()


def check(case, delivery):
    attachment = case_attachment(case)
    if attachment is None:
        raise ValueError("TC03 requires a sensor log")
    finding = re.search(
        r"sample\s+([\d,]+).*?value\s+([\d.]+).*?anomaly score\s+([\d.]+)",
        delivery.summary, re.IGNORECASE | re.DOTALL,
    )
    supported = False
    if finding:
        position = int(finding[1].replace(",", ""))
        first, last = case["expected"]["anomaly_sample_range"]
        if first <= position <= last:
            readings = attachment[1].decode().splitlines()
            supported = abs(float(finding[2].rstrip(".")) - float(readings[position].split(",")[-1])) < 0.01
    return {
        "correct_route": delivery.mailbox == case["expected"]["mailbox"],
        "attachment_evidence": supported,
    }
