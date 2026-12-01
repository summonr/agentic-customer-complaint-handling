"""Local simulation controls. The worker only reports message progress."""

import asyncio
import json
import sqlite3
from contextlib import asynccontextmanager, closing
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from random import sample, shuffle
from time import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from fixtures import BY_ID, POOLS
from utilities import batch_status
from utilities.samples import ADDRESSES, submit_to_central


class AttachmentPercent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    billing: int = Field(default=50, ge=0, le=100)
    orders: int = Field(default=50, ge=0, le=100)
    technical: int = Field(default=50, ge=0, le=100)
    review: int = Field(default=50, ge=0, le=100)


class Config(BaseModel):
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
                fixture_id TEXT
            );
            CREATE INDEX IF NOT EXISTS planned_batch ON planned(batch,seq);
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(planned)")}
        if "fixture_id" not in columns:
            db.execute("ALTER TABLE planned ADD COLUMN fixture_id TEXT")
        db.execute("INSERT OR IGNORE INTO simulation VALUES(1, ?, 'ready', ?, 0)",
                   (uuid4().hex, Config().model_dump_json()))
        # After an interrupted SMTP submission, never submit the same message twice.
        db.execute("""UPDATE messages SET status='Send interrupted' WHERE status='Sending'
                      AND id IN (SELECT id FROM planned)""")


def snapshot():
    with closing(batch_status.connect()) as db:
        db.row_factory = sqlite3.Row
        run = db.execute("SELECT * FROM simulation").fetchone()
        rows = db.execute("""SELECT p.id,p.expected,p.subject,p.body,p.fixture_id,m.status,m.mailbox,m.delivery,m.started,m.finished,
            m.tool_started,m.tool_finished,m.tool_observation
            FROM planned p LEFT JOIN messages m ON p.id=m.id
            WHERE p.batch=? ORDER BY p.seq""", (run["batch"],)).fetchall()
    emails = []
    for row in rows:
        email = dict(row)
        fixture = BY_ID.get(email.pop("fixture_id"))
        email["attachment"] = fixture.filename if fixture else None
        emails.append(email)
    correct = sum(r["status"] == "Delivered" and r["expected"] == r["mailbox"] for r in rows)
    wrong = sum(r["status"] == "Delivered" and r["expected"] != r["mailbox"] for r in rows)
    failed = sum(r["status"] in {"Send failed", "Send interrupted"} for r in rows)
    complete = rows and correct + wrong + failed == len(rows)
    return {"batch": run["batch"], "mode": "complete" if complete else run["mode"],
            "config": Config.model_validate_json(run["config"]).model_dump(), "emails": emails,
            "correct": correct, "wrong": wrong, "failed": failed}


def next_email():
    with closing(batch_status.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        batch, mode, due, config = db.execute("SELECT batch,mode,due,config FROM simulation").fetchone()
        if mode != "running" or due > time():
            return
        row = db.execute("""SELECT id,subject,body,fixture_id FROM planned WHERE batch=? AND
            NOT EXISTS (SELECT 1 FROM messages WHERE messages.id=planned.id) ORDER BY seq LIMIT 1""",
                         (batch,)).fetchone()
        if not row:
            return
        mid, subject, body, fixture_id = row
        db.execute("INSERT INTO messages(id,batch,subject,started,status) VALUES(?,?,?,?, 'Sending')",
                   (mid, batch, subject, time()))
        db.execute("UPDATE simulation SET due=?", (time() + json.loads(config)["seconds"],))
    message = EmailMessage()
    message["Message-ID"] = f"<{mid}>"
    message["From"] = "Simulation Customer <customer@demo.test>"
    message["To"] = ADDRESSES["central"]
    message["Subject"] = subject
    message["Date"] = formatdate()
    message.set_content(body)
    if fixture_id:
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


@asynccontextmanager
async def lifespan(app):
    setup()
    task = asyncio.create_task(dispatch())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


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
            draws = []
            for team in POOLS:
                count = getattr(config, team)
                percent = getattr(config.attachment_percent, team)
                attached = (count * percent + 50) // 100
                for has_file, size in [(True, attached), (False, count - attached)]:
                    draws.extend((team, fixture) for fixture in sample(POOLS[team][has_file], size))
            if not draws:
                raise HTTPException(422, "Choose at least one email.")
            shuffle(draws)
            db.executemany("""INSERT INTO planned(id,batch,expected,subject,body,seq,fixture_id)
                VALUES(?,?,?,?,?,?,?)""", [
                (make_msgid(domain="demo.test").strip("<>"), batch, team, fixture.subject,
                 fixture.body, seq, fixture.id)
                for seq, (team, fixture) in enumerate(draws)
            ])
            db.execute("UPDATE simulation SET config=?", (config.model_dump_json(),))
        if mode != "running":
            db.execute("UPDATE simulation SET mode='running',due=0")
    return snapshot()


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
