import json

import httpx
import pytest

from agent import model, tools
from agent.graph import graph
from utilities import mailpit


@pytest.mark.parametrize(
    "filename,actions,expected",
    [
        ("data.csv", ["billing"], "billing"),
        ("data.csv", ["inspect_attachment", "technical"], "technical"),
        ("data.csv", ["inspect_attachment", "inspect_attachment"], "review"),
        ("", ["inspect_attachment"], "review"),
    ],
)
def test_agent_decisions(monkeypatch, filename, actions, expected):
    finding = "TSPulse ranked sample 1604 highest for unusual behavior (value 127.2, anomaly score 0.891)."
    calls = []
    deliveries = []
    answers = iter(actions)

    def respond(url, **kwargs):
        calls.append(kwargs["json"])
        content = json.dumps({"action": next(answers), "problem": "Help requested", "routing_reason": "Customer needs assistance"})
        return httpx.Response(200, request=httpx.Request("POST", url), json={"message": {"content": content}})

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
    inspected = len(actions) == 2
    assert deliveries == [("original", expected)]
    assert len(calls) == len(actions)
    if inspected:
        evidence = json.loads(calls[1]["messages"][1]["content"])
        assert evidence["observation"] == finding
        assert "inspect_attachment" not in calls[1]["format"]["properties"]["action"]["enum"]
