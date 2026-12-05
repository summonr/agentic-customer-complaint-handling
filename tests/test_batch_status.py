from utilities import batch_status


def test_delivery_stays_visible_after_late_status_updates(tmp_path, monkeypatch):
    monkeypatch.setenv("BATCH_STATUS_DB", str(tmp_path / "status.sqlite"))
    batch_status.initialize()
    batch_status.register({"Message-ID": "<test@demo.test>", "Subject": "Order"}, "demo")
    batch_status.update("test@demo.test", "Qwen deciding")
    batch_status.update("<test@demo.test>", "Queued")
    assert batch_status.rows("demo")[0]["status"] == "Qwen deciding"

    batch_status.update("test@demo.test", "Delivered", result={"team": "orders", "forwarded_id": "copy"},
                        trace="trace", experiment="1")
    batch_status.update("test@demo.test", "Forwarding")
    row, = batch_status.rows("demo")
    assert (row["status"], row["delivery"], row["trace"]) == ("Delivered", "copy", "trace")


def test_existing_database_gains_nullable_tool_fields(tmp_path, monkeypatch):
    import sqlite3

    path = tmp_path / "old-status.sqlite"
    monkeypatch.setenv("BATCH_STATUS_DB", str(path))
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE messages (id TEXT PRIMARY KEY, batch TEXT, started REAL, finished REAL)")
        db.execute("INSERT INTO messages VALUES ('id', 'historical', 1, 2)")

    batch_status.initialize()
    batch_status.initialize()
    row, = batch_status.rows("historical")
    assert row["finished"] == 2
    assert (row["tool_started"], row["tool_finished"], row["tool_observation"]) == (None, None, None)


def test_tspulse_request_and_observation_are_visible_during_graph_run(tmp_path, monkeypatch):
    import httpx
    from typing import TypedDict

    from langgraph.graph import END, START, StateGraph

    from utilities import tspulse
    from utilities.batch_observer import invoke_with_progress

    monkeypatch.setenv("BATCH_STATUS_DB", str(tmp_path / "status.sqlite"))
    batch_status.initialize()
    message_id = "<tool@demo.test>"
    batch_status.register({"Message-ID": message_id, "Subject": "Sensor"}, "demo")

    class State(TypedDict, total=False):
        rfc_message_id: str
        observation: str

    def inspect_attachment(state):
        assert "skipped" in tspulse.inspect_series([70, 71])
        assert batch_status.rows("demo")[0]["tool_started"] is None
        return {"observation": tspulse.inspect_series([70] * 2048)}

    def respond(url, **kwargs):
        pending, = batch_status.rows("demo")
        assert pending["status"] == "Inspecting attachment"
        assert pending["tool_started"] and pending["tool_finished"] is None
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"sample": 1600, "value": 95, "score": 0.83})

    monkeypatch.setattr(tspulse.httpx, "post", respond)
    builder = StateGraph(State)
    builder.add_node(inspect_attachment)
    builder.add_edge(START, "inspect_attachment")
    builder.add_edge("inspect_attachment", END)
    result = invoke_with_progress(builder.compile().invoke, {"rfc_message_id": message_id}, "1")
    row, = batch_status.rows("demo")
    assert row["tool_started"] <= row["tool_finished"]
    assert row["tool_observation"] == result["observation"]
    assert "sample 1600" in row["tool_observation"]
    assert tspulse.on_request.get() is None
