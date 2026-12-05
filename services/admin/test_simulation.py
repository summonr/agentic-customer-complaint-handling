import asyncio
import sqlite3
from collections import Counter
from contextlib import closing

import app as simulator
from utilities import batch_status


def test_existing_plain_batch_can_resume(tmp_path, monkeypatch):
    path = tmp_path / "previous.sqlite"
    monkeypatch.setenv("BATCH_STATUS_DB", str(path))
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE simulation (singleton INTEGER PRIMARY KEY, batch TEXT, mode TEXT, config TEXT, due REAL);
            CREATE TABLE planned (id TEXT PRIMARY KEY, batch TEXT, expected TEXT, subject TEXT, body TEXT, seq INTEGER);
            INSERT INTO simulation VALUES (1, 'old', 'paused', '{"seconds":2,"billing":1,"orders":0,"technical":0,"review":0}', 0);
            INSERT INTO planned VALUES ('old@demo.test', 'old', 'billing', 'Invoice', 'Where is my bill?', 0);
        """)
    simulator.setup()
    saved = simulator.snapshot()
    assert saved["mode"] == "paused"
    assert set(saved["config"]["attachment_percent"].values()) == {50}
    assert saved["emails"][0]["attachment"] is None
    asyncio.run(simulator.start(simulator.Config(**saved["config"])))
    sent = []
    monkeypatch.setattr(simulator, "submit_to_central", sent.append)
    simulator.next_email()
    assert sent[0].get_content().strip() == "Where is my bill?"
    assert not list(sent[0].iter_attachments())


def test_planning_percentages_and_sending(tmp_path, monkeypatch):
    monkeypatch.setenv("BATCH_STATUS_DB", str(tmp_path / "simulation.sqlite"))
    simulator.setup()
    config = simulator.Config(billing=4, orders=4, technical=3, review=1,
                              attachment_percent={"billing": 0, "orders": 100, "technical": 50, "review": 0})
    plan = asyncio.run(simulator.start(config))["emails"]
    assert len({row["id"] for row in plan}) == len(plan) == 12
    assert Counter(row["expected"] for row in plan if row["attachment"]) == {"orders": 4, "technical": 2}
    assert len({(row["subject"], row["body"]) for row in plan}) == 12

    sent = []
    monkeypatch.setattr(simulator, "submit_to_central", sent.append)
    for row in plan:
        with closing(batch_status.connect()) as db, db:
            db.execute("UPDATE simulation SET due=0")
        simulator.next_email()
        message = sent[-1]
        assert message["Subject"] == row["subject"]
        assert row["body"] == message.get_body().get_content().rstrip("\n")
        assert [part.get_filename() for part in message.iter_attachments()] == (
            [row["attachment"]] if row["attachment"] else []
        )
        # Exercise both result drill-downs, independently of classifier quality.
        mailbox = row["expected"] if row["expected"] != "review" else "billing"
        batch_status.update(row["id"], "Delivered", result={"team": mailbox, "forwarded_id": "copy"})
    results = simulator.snapshot()
    assert (results["correct"], results["wrong"], results["mode"]) == (11, 1, "complete")
    assert all(row["body"] and row["delivery"] for row in results["emails"])
