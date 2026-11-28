"""Tests for attaching time series findings to the forwarded email."""

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser

from agent.nodes import format_findings
from utilities.mailpit import append_note

FINDINGS = {
    "complaint_behavior": "irregular heart rate",
    "behavior_found": True,
    "evidence": [{"location": "sample 7-9", "values": [79.0, 76.0], "magnitude": "+5 bpm", "duration": "2 min"}],
    "summary": "Short rise around sample 7.",
}


def test_format_findings_lists_evidence():
    note = format_findings(FINDINGS)
    assert "Found in data: yes" in note
    assert "- sample 7-9: +5 bpm over 2 min (values: 79.0, 76.0)" in note


def test_append_note_keeps_body_headers_and_attachments():
    message = EmailMessage()
    message["Message-ID"] = "<probe@demo.test>"
    message["Subject"] = "Heart rate"
    message.set_content("Please check the attached data.")
    message.add_attachment(b"hr\n70\n71\n", maintype="text", subtype="csv", filename="hr.csv")

    raw = append_note(message.as_bytes(), "triage-notes.txt", "Found in data: yes\n")
    result = BytesParser(policy=policy.default).parsebytes(raw)

    assert result["Message-ID"] == "<probe@demo.test>"
    assert result.get_body(("plain",)).get_content().strip() == "Please check the attached data."
    attachments = {part.get_filename(): part.get_content() for part in result.iter_attachments()}
    assert attachments["hr.csv"] == "hr\n70\n71\n"
    assert attachments["triage-notes.txt"] == "Found in data: yes\n"
