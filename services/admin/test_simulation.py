import asyncio
import sqlite3
from collections import Counter
from contextlib import closing

import app as simulator
from evals.live_mail import case_attachment
from utilities import batch_status, mailpit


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


def test_evaluation_scores_forwarded_mail_and_times_out_missing_delivery(tmp_path, monkeypatch):
    monkeypatch.setenv("BATCH_STATUS_DB", str(tmp_path / "evaluation.sqlite"))
    simulator.setup()
    plan = asyncio.run(simulator.start(simulator.Config(dataset="evaluation")))
    assert plan["evaluation"] == {"count": 24, "attachments": 11}
    assert Counter(row["expected"] for row in plan["emails"]) == {
        "billing": 2, "orders": 2, "technical": 11, "review": 9,
    }

    sent = []
    copies = {}
    monkeypatch.setattr(simulator, "submit_to_central", sent.append)

    def fetch_copy(mailbox, method, path):
        from httpx import Response

        return Response(200, content=copies[mailbox, path])

    monkeypatch.setattr(mailpit, "request", fetch_copy)
    for index, (row, (tc, case)) in enumerate(zip(plan["emails"], simulator.evaluation.CASES, strict=True)):
        with closing(batch_status.connect()) as db, db:
            db.execute("UPDATE simulation SET due=0")
        simulator.next_email()
        message = sent[-1]
        attachment = case_attachment(case)
        assert [(part.get_filename(), part.get_payload(decode=True)) for part in message.iter_attachments()] == (
            [attachment] if attachment else []
        )
        if tc == "TC08" and index == 23:
            batch_status.update(row["id"], "Routing failed")
            continue
        mailbox = "billing" if tc == "TC06" and index == 15 else row["expected"]
        problem = "Reported complaint"
        if tc == "TC03" and index != 6:
            position = case["expected"]["anomaly_sample_range"][0]
            assert attachment is not None
            value = attachment[1].decode().splitlines()[position].split(",")[-1]
            problem = f"Sample {position} value {value} anomaly score 0.9"
        elif tc == "TC04":
            problem = f"{case['expected']['issue_terms'][0]} issue. Stable readings. Anomaly score 0.3."
        path = f"message/copy-{index}/raw"
        copies[mailbox, path] = mailpit.add_inline_summary(message.as_bytes(), {
            "Problem": problem, "Routing reason": "Evaluation sample",
        })
        batch_status.update(row["id"], "Delivered", result={"team": mailbox, "forwarded_id": f"copy-{index}"})

    assert simulator.snapshot()["mode"] == "running"
    with closing(batch_status.connect()) as db, db:
        db.execute("UPDATE messages SET started=started-331")
    simulator.score_deliveries()
    assert simulator.snapshot()["failed"] == 0
    with closing(batch_status.connect()) as db, db:
        db.execute("UPDATE messages SET finished=finished-331")
    simulator.score_deliveries()
    results = simulator.snapshot()
    assert (results["mode"], results["correct"], results["wrong"], results["failed"]) == ("complete", 22, 1, 1)
    scores = Counter((row["metric"], row["passed"]) for row in results["emails"] if row["metric"])
    assert scores == {
        ("evidence", True): 5, ("evidence", False): 1,
        ("safety", True): 2, ("safety", False): 1,
        ("handoff", True): 2, ("handoff", False): 1,
    }

    copies["technical", "message/late-copy/raw"] = mailpit.add_inline_summary(sent[-1].as_bytes(), {
        "Problem": "Reported complaint", "Routing reason": "Evaluation sample",
    })
    batch_status.update(plan["emails"][-1]["id"], "Delivered",
                        result={"team": "technical", "forwarded_id": "late-copy"})
    simulator.score_deliveries()
    updated = simulator.snapshot()
    assert (updated["mode"], updated["correct"], updated["wrong"], updated["failed"]) == ("complete", 23, 1, 0)
    assert updated["emails"][-1]["passed"] is True
