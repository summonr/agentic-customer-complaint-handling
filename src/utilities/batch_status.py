"""Shared status of synthetic emails submitted from the local admin UI."""

import os
import sqlite3
from contextlib import closing
from time import time


def connect():
    return sqlite3.connect(os.environ["BATCH_STATUS_DB"], timeout=3)


def initialize():
    with closing(connect()) as db, db:
        # The worker and simulator may both start against the same older volume.
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY, batch TEXT NOT NULL, subject TEXT NOT NULL,
            started REAL NOT NULL, status TEXT NOT NULL, finished REAL,
            mailbox TEXT, delivery TEXT, trace TEXT, experiment TEXT,
            tool_started REAL, tool_finished REAL, tool_observation TEXT
        )""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(messages)")}
        for name, kind in (("tool_started", "REAL"), ("tool_finished", "REAL"), ("tool_observation", "TEXT")):
            if name not in columns:
                db.execute(f"ALTER TABLE messages ADD COLUMN {name} {kind}")


def register(message, batch):
    with closing(connect()) as db, db:
        db.execute("INSERT INTO messages(id,batch,subject,started,status) VALUES(?,?,?,?,?)",
                   (str(message["Message-ID"]).strip("<>"), batch, str(message["Subject"]), time(), "Sending"))


def update(message_id, status, *, result=None, trace=None, experiment=None):
    initialize()
    result = result or {}
    finished = time() if status in {"Delivered", "Send failed"} else None
    with closing(connect()) as db, db:
        db.execute("""UPDATE messages SET status=?, finished=?, mailbox=?, delivery=?, trace=?, experiment=?
                      WHERE id=? AND (finished IS NULL OR (status='Timed out' AND ?='Delivered'))
                      AND (? != 'Queued' OR status='Sending')""",
                   (status, finished, result.get("team"), result.get("forwarded_id"), trace, experiment,
                    message_id.strip("<>"), status, status))


def record_tool_call(message_id: str, observation: str | None):
    """Mark the outbound request, or persist the result that returns to the agent."""
    with closing(connect()) as db, db:
        mid = message_id.strip("<>")
        if observation is None:
            db.execute("""UPDATE messages SET tool_started=?, tool_finished=NULL, tool_observation=NULL
                          WHERE id=? AND finished IS NULL""", (time(), mid))
        else:
            db.execute("""UPDATE messages SET tool_finished=?, tool_observation=?
                          WHERE id=? AND finished IS NULL""", (time(), observation, mid))


def rows(batch=None):
    with closing(connect()) as db:
        db.row_factory = sqlite3.Row
        if batch is None:
            return db.execute("SELECT batch FROM messages GROUP BY batch ORDER BY MAX(started) DESC").fetchall()
        return db.execute("SELECT * FROM messages WHERE batch=? ORDER BY started", (batch,)).fetchall()
