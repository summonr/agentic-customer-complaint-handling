"""End-to-end check that a CSV attachment in Central is downloaded and parsed."""

from email import policy
from email.parser import BytesParser
from uuid import uuid4

from agent import model
from agent.graph import run_triage
from utilities.mailpit import DESTINATIONS, request
from utilities.send_email import SAMPLES, submit_to_central


def test_triage_extracts_time_series_from_csv_attachment(monkeypatch):
    monkeypatch.setattr(model, "decide", lambda subject, body, filename, observation:
                        model.NextAction(action="technical" if observation else "inspect_attachment",
                                         problem="Odd readings", routing_reason="Device issue"))
    probe_id = uuid4().hex
    rfc_message_id = f"<{probe_id}@demo.test>"
    message = BytesParser(policy=policy.SMTP).parsebytes(SAMPLES["health"].read_bytes())
    message.replace_header("Subject", f"Attachment probe {probe_id}")
    message["Message-ID"] = rfc_message_id

    try:
        submit_to_central(message)
        result = run_triage({"rfc_message_id": rfc_message_id})
        assert result["attachment"]["filename"] == "heart_rate_log.csv"
        assert "heart_rate" in result["observation"]
        assert "TSPulse ranked sample" in result["observation"]
        assert result["team"] in DESTINATIONS
    finally:
        for mailbox in ("central", *DESTINATIONS):
            request(mailbox, "DELETE", "search", params={"query": f"subject:{probe_id}"})
