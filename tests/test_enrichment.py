"""Tests for attaching time series findings to the forwarded email."""

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser

import httpx

from agent.tools import inspect_attachment
from utilities import tspulse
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
    assert plain.startswith("Agent:\n\nName: Alex Morgan\n")
    assert "Attachment: Yes\nRouting reason: Invoice dispute\n\nOriginal email:\n\nOriginal message" in plain
    assert "Agent:<br><br>Name: Alex Morgan" in html
    assert "Invoice dispute<br><br>Original email:<br><br>Original message" in html
    assert "Problem: Check &lt;charge&gt;" in html
    assert "Original message" in plain and "Original message" in html
    assert result["References"] == message["References"]
    assert next(result.iter_attachments()).get_content() == b"{}"


def test_model_observation_returns_to_qwen_and_receiving_team(monkeypatch):
    def infer(url, *, json, timeout):
        assert list(json) == ["values"]
        assert len(json["values"]) == 2048
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"sample": 1600, "value": 95, "score": 0.83})

    monkeypatch.setattr(tspulse.httpx, "post", infer)
    csv = b"sensor\n" + b"70\n" * 2048
    monkeypatch.setattr("utilities.mailpit.get_attachment_data", lambda *_: csv)
    observation = inspect_attachment("abc", {"part_id": "2", "filename": "readings.csv"})
    assert "sample 1600" in observation


def test_short_series_and_timeout(monkeypatch):
    assert "skipped" in tspulse.inspect_series([1, 2])

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(tspulse.httpx, "post", timeout)
    assert "timed out" in tspulse.inspect_series([1] * 2048)
