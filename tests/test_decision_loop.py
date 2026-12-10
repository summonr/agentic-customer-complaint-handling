import json

import httpx
import pytest

from agent import model, tools
from agent.graph import graph
from utilities import mailpit


def reply(label, inspect=False):
    return json.dumps({"issues": [{"summary": "Help requested", "label": label}], "problem": "Help requested",
                       "routing_reason": "Customer needs assistance", "attachment_has_sensor_readings": inspect})


@pytest.mark.parametrize(
    "filename,replies,expected",
    [
        ("data.csv", [reply("money")], "billing"),
        ("data.csv", [reply("device_or_app", inspect=True), reply("device_or_app")], "technical"),
        ("data.csv", [reply("device_or_app", inspect=True), "not json"], "review"),
        # Without an attachment the schema has no inspection flag, so the request can't loop.
        ("", [reply("money", inspect=True)], "billing"),
    ],
)
def test_agent_decisions(monkeypatch, filename, replies, expected):
    finding = "TSPulse ranked sample 1604 highest for unusual behavior (value 127.2, anomaly score 0.891)."
    calls = []
    deliveries = []
    answers = iter(replies)

    def respond(url, **kwargs):
        calls.append(kwargs["json"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"message": {"content": next(answers)}})

    def deliver(message_id, team, summary):
        assert summary["Attachment"] == ("Yes" if filename else "No")
        if team == "technical":
            assert finding in summary["Problem"]
        deliveries.append((message_id, team))
        return team, "copy"

    monkeypatch.setenv("OLLAMA_URL", "http://ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "test")
    monkeypatch.setattr(model.httpx, "post", respond)
    monkeypatch.setattr(mailpit, "read_complaint", lambda _: ("Help", "Please check."))
    monkeypatch.setattr(mailpit, "read_attachment_info", lambda _: {"filename": filename} if filename else None)
    monkeypatch.setattr(tools, "inspect_attachment", lambda *_: finding)
    monkeypatch.setattr(mailpit, "forward", deliver)

    result = graph.invoke({"message_id": "original"})
    assert result["team"] == expected
    assert deliveries == [("original", expected)]
    assert len(calls) == len(replies)
    if not filename:
        assert "attachment_has_sensor_readings" not in calls[0]["format"]["properties"]
    if len(replies) == 2:
        # The model labels the email alone after inspection; the finding is added to the summary in code.
        evidence = json.loads(calls[1]["messages"][1]["content"])
        assert "observation" not in evidence and "attachment" not in evidence
        assert "attachment_has_sensor_readings" not in calls[1]["format"]["properties"]
