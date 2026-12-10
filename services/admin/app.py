"""Local simulation controls. The worker only reports message progress."""

import asyncio
import json
import logging
import sqlite3
from contextlib import asynccontextmanager, closing
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from random import sample, shuffle
from time import time
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from httpx import HTTPError
from pydantic import BaseModel, ConfigDict, Field

import evaluation
from fixtures import BY_ID, POOLS
from evals.live_mail import case_attachment
from utilities import batch_status, mailpit
from utilities.samples import ADDRESSES, submit_to_central

logger = logging.getLogger(__name__)


class AttachmentPercent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    billing: int = Field(default=50, ge=0, le=100)
    orders: int = Field(default=50, ge=0, le=100)
    technical: int = Field(default=50, ge=0, le=100)
    review: int = Field(default=50, ge=0, le=100)


class Config(BaseModel):
    dataset: Literal["random", "evaluation"] = "random"
    attachment_percent: AttachmentPercent = Field(default_factory=AttachmentPercent)
    seconds: float = Field(default=2, ge=0.25, le=300)
    billing: int = Field(default=1, ge=0, le=20)
    orders: int = Field(default=1, ge=0, le=20)
    technical: int = Field(default=1, ge=0, le=20)
    review: int = Field(default=0, ge=0, le=20)


def setup():
    batch_status.initialize()
    with closing(batch_status.connect()) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS simulation (
                singleton INTEGER PRIMARY KEY, batch TEXT, mode TEXT, config TEXT, due REAL
            );
            CREATE TABLE IF NOT EXISTS planned (
                id TEXT PRIMARY KEY, batch TEXT, expected TEXT, subject TEXT, body TEXT, seq INTEGER,
                fixture_id TEXT, evaluation TEXT, passed INTEGER
            );
            CREATE INDEX IF NOT EXISTS planned_batch ON planned(batch,seq);
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(planned)")}
        for name, kind in (("fixture_id", "TEXT"), ("evaluation", "TEXT"), ("passed", "INTEGER")):
            if name not in columns:
                db.execute(f"ALTER TABLE planned ADD COLUMN {name} {kind}")
        db.execute("INSERT OR IGNORE INTO simulation VALUES(1, ?, 'ready', ?, 0)",
                   (uuid4().hex, Config().model_dump_json()))
        # After an interrupted SMTP submission, never submit the same message twice.
        db.execute("""UPDATE messages SET status='Send interrupted' WHERE status='Sending'
                      AND id IN (SELECT id FROM planned)""")


def snapshot():
    with closing(batch_status.connect()) as db:
        db.row_factory = sqlite3.Row
        run = db.execute("SELECT * FROM simulation").fetchone()
        rows = db.execute("""SELECT p.id,p.expected,p.subject,p.body,p.fixture_id,p.evaluation,p.passed,
            m.status,m.mailbox,m.delivery,m.started,m.finished,
            m.tool_started,m.tool_finished,m.tool_observation
            FROM planned p LEFT JOIN messages m ON p.id=m.id
            WHERE p.batch=? ORDER BY p.seq""", (run["batch"],)).fetchall()
    emails = []
    for row in rows:
        email = dict(row)
        fixture = BY_ID.get(email.pop("fixture_id"))
        spec = email.pop("evaluation")
        tc, case = json.loads(spec) if spec else (None, {})
        email["attachment"] = (case.get("attachment") or {}).get("filename") if spec else (fixture.filename if fixture else None)
        email["metric"] = evaluation.METRICS.get(tc)
        email["passed"] = False if row["status"] == "Timed out" else (
            None if row["passed"] is None else bool(row["passed"])
        )
        emails.append(email)
    correct = sum(r["status"] == "Delivered" and r["expected"] == r["mailbox"] for r in rows)
    wrong = sum(r["status"] == "Delivered" and r["expected"] != r["mailbox"] for r in rows)
    failed = sum(r["status"] in {"Send failed", "Send interrupted", "Timed out"} for r in rows)
    complete = (rows and correct + wrong + failed == len(rows)
                and all(not email["metric"] or email["passed"] is not None for email in emails))
    return {"batch": run["batch"], "mode": "complete" if complete else run["mode"],
            "config": Config.model_validate_json(run["config"]).model_dump(), "emails": emails,
            "correct": correct, "wrong": wrong, "failed": failed,
            "evaluation": {"count": len(evaluation.CASES),
                           "attachments": sum("attachment" in case for _, case in evaluation.CASES)}}


def next_email():
    with closing(batch_status.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        batch, mode, due, config = db.execute("SELECT batch,mode,due,config FROM simulation").fetchone()
        if mode != "running" or due > time():
            return
        row = db.execute("""SELECT id,subject,body,fixture_id,evaluation FROM planned WHERE batch=? AND
            NOT EXISTS (SELECT 1 FROM messages WHERE messages.id=planned.id) ORDER BY seq LIMIT 1""",
                         (batch,)).fetchone()
        if not row:
            return
        mid, subject, body, fixture_id, spec = row
        db.execute("INSERT INTO messages(id,batch,subject,started,status) VALUES(?,?,?,?, 'Sending')",
                   (mid, batch, subject, time()))
        db.execute("UPDATE simulation SET due=?", (time() + json.loads(config)["seconds"],))
    message = EmailMessage()
    message["Message-ID"] = f"<{mid}>"
    message["From"] = "Evaluation <eval@demo.test>" if spec else "Simulation Customer <customer@demo.test>"
    message["To"] = ADDRESSES["central"]
    message["Subject"] = subject
    message["Date"] = formatdate()
    message.set_content(body)
    if spec:
        _, case = json.loads(spec)
        if attachment := case_attachment(case):
            filename, data = attachment
            message.add_attachment(data, maintype="application", subtype="octet-stream", filename=filename)
    elif fixture_id:
        BY_ID[fixture_id].attach_to(message)
    try:
        submit_to_central(message)
    except OSError:
        batch_status.update(mid, "Send failed")
    else:
        batch_status.update(mid, "Queued")


async def dispatch():
    while True:
        await asyncio.to_thread(next_email)
        await asyncio.sleep(0.2)


def score_deliveries():
    deadline = time() - 330
    with closing(batch_status.connect()) as db, db:
        db.row_factory = sqlite3.Row
        run = db.execute("SELECT batch,config FROM simulation").fetchone()
        if json.loads(run["config"]).get("dataset") != "evaluation":
            return
        batch = run["batch"]
        # Allow already-submitted messages to finish while the worker is still delivering the batch.
        db.execute("""UPDATE messages SET status='Timed out',finished=? WHERE batch=? AND finished IS NULL
            AND status!='Send interrupted' AND id IN (SELECT id FROM planned WHERE batch=? AND evaluation IS NOT NULL)
            AND NOT EXISTS (SELECT 1 FROM planned p LEFT JOIN messages m ON m.id=p.id
                            WHERE p.batch=? AND (m.started IS NULL OR m.started>?
                            OR (m.status='Delivered' AND m.finished>?)))""",
                   (time(), batch, batch, batch, deadline, deadline))
        rows = db.execute("""SELECT m.*,p.evaluation FROM planned p JOIN messages m ON m.id=p.id
            WHERE p.batch=? AND p.passed IS NULL AND (m.finished IS NOT NULL OR m.status='Send interrupted')
            AND m.status!='Timed out'
            AND json_extract(p.evaluation,'$[0]') IN ('TC03','TC04','TC06','TC08')""", (batch,)).fetchall()
    for row in rows:
        tc, case = json.loads(row["evaluation"])
        passed = evaluation.passed(tc, case, row)
        with closing(batch_status.connect()) as db, db:
            db.execute("UPDATE planned SET passed=? WHERE id=?", (passed, row["id"]))


def recover_late_deliveries():
    """Pick up deliveries the worker made while timed-out results were frozen."""
    with closing(batch_status.connect()) as db:
        ids = db.execute("""SELECT id FROM messages WHERE status='Timed out'
            AND batch=(SELECT batch FROM simulation)""").fetchall()
    for (message_id,) in ids:
        try:
            routed = mailpit.find_routed(message_id)
        except HTTPError:
            logger.exception("Could not look up delivery %s", message_id)
            continue
        if routed:
            mailbox, copy = routed
            delivered_at = datetime.fromisoformat(copy["Created"]).timestamp()
            with closing(batch_status.connect()) as db, db:
                updated = db.execute("""UPDATE messages SET status='Delivered',finished=?,mailbox=?,delivery=?
                    WHERE id=? AND status='Timed out'""", (delivered_at, mailbox, copy["ID"], message_id))
                if updated.rowcount:
                    db.execute("UPDATE planned SET passed=NULL WHERE id=?", (message_id,))


async def score():
    await asyncio.to_thread(recover_late_deliveries)
    while True:
        await asyncio.to_thread(score_deliveries)
        await asyncio.sleep(0.7)


@asynccontextmanager
async def lifespan(app):
    setup()
    tasks = [asyncio.create_task(dispatch()), asyncio.create_task(score())]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse("index.html")


@app.get("/api/state")
def state():
    return snapshot()


@app.post("/api/start")
async def start(config: Config):
    with closing(batch_status.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        batch, mode = db.execute("SELECT batch,mode FROM simulation").fetchone()
        if mode == "ready":
            if config.dataset == "evaluation":
                plan = [(case["expected"]["mailbox"], case["subject"], case["body"], None, json.dumps([tc, case]))
                        for tc, case in evaluation.CASES]
            else:
                plan = random_plan(config)
            if not plan:
                raise HTTPException(422, "Choose at least one email.")
            db.executemany("""INSERT INTO planned(id,batch,seq,expected,subject,body,fixture_id,evaluation)
                VALUES(?,?,?,?,?,?,?,?)""", [
                (make_msgid(domain="demo.test").strip("<>"), batch, seq, *entry)
                for seq, entry in enumerate(plan)
            ])
            db.execute("UPDATE simulation SET config=?", (config.model_dump_json(),))
        if mode != "running":
            db.execute("UPDATE simulation SET mode='running',due=0")
    return snapshot()


def random_plan(config):
    plan = []
    for team, pool in POOLS.items():
        count = getattr(config, team)
        percent = getattr(config.attachment_percent, team)
        attached = (count * percent + 50) // 100
        for has_file, size in [(True, attached), (False, count - attached)]:
            plan.extend((team, fixture.subject, fixture.body, fixture.id, None)
                        for fixture in sample(pool[has_file], size))
    shuffle(plan)
    return plan


@app.post("/api/stop")
async def stop():
    with closing(batch_status.connect()) as db, db:
        db.execute("UPDATE simulation SET mode='paused' WHERE mode='running'")
    return snapshot()


@app.post("/api/reset")
async def reset():
    with closing(batch_status.connect()) as db, db:
        db.execute("UPDATE simulation SET batch=?,mode='ready',due=0", (uuid4().hex,))
    return snapshot()
