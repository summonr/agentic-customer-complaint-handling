"""Tests for attaching time series findings to the forwarded email."""

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import monotonic, sleep

import pytest

from agent import tools
from agent.tools import format_findings, inspect_attachment
from utilities.opentslm import OpenTSLMTimeout, analyze_behavior_in_timeseries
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


TIMESERIES = {"label": "heart_rate", "values": [72.0, 75.0], "metadata": {"count": 2}}


def test_slow_opentslm_is_skipped_after_the_time_budget(monkeypatch):
    class SlowHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            sleep(3)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("OPENTSLM_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("OPENTSLM_TIMEOUT", "0.5")
    try:
        start = monotonic()
        with pytest.raises(OpenTSLMTimeout) as raised:
            analyze_behavior_in_timeseries("irregular heart rate", TIMESERIES)
        assert raised.value.budget == 0.5
        assert monotonic() - start < 2
    finally:
        server.shutdown()


def test_unreachable_opentslm_is_skipped_quickly(monkeypatch):
    monkeypatch.setenv("OPENTSLM_URL", "http://127.0.0.1:9")
    start = monotonic()
    assert analyze_behavior_in_timeseries("irregular heart rate", TIMESERIES) is None
    assert monotonic() - start < 3


def test_timeout_reaches_the_team_as_a_note(monkeypatch):
    monkeypatch.setattr(tools.mailpit, "get_attachment_data", lambda message_id, part_id: b"hr\n70\n71\n")
    monkeypatch.setattr(tools.mailpit, "read_complaint", lambda message_id: ("Heart rate", "Odd values."))

    def time_out(complaint_text, timeseries_data):
        raise OpenTSLMTimeout(60)

    monkeypatch.setattr(tools.opentslm, "analyze_behavior_in_timeseries", time_out)

    observation, note = inspect_attachment("abc", {"part_id": "2", "filename": "hr.csv"})
    assert observation == note
    assert "did not finish within 60 s" in note


def test_inline_summary_preserves_both_body_formats_and_attachment():
    from utilities.mailpit import add_inline_summary

    message = EmailMessage()
    message["From"] = "Alex Morgan <alex@example.test>"
    message["References"] = "<original@example.test>"
    message.set_content("Original message")
    message.add_alternative("<html><body>Original message</body></html>", subtype="html")
    message.add_attachment(b"{}", maintype="application", subtype="json", filename="data.json")
    fields = {"Problem": "Check <charge>", "Attachment": "Yes", "Routing reason": "Invoice dispute"}
    result = BytesParser(policy=policy.default).parsebytes(add_inline_summary(message.as_bytes(), fields))
    plain = result.get_body(("plain",)).get_content()
    html = result.get_body(("html",)).get_content()
    assert "Name: Alex Morgan" in plain and "Attachment: Yes" in plain
    assert "Problem: Check &lt;charge&gt;" in html
    assert "Original message" in plain and "Original message" in html
    assert result["References"] == message["References"]
    assert next(result.iter_attachments()).get_content() == b"{}"
