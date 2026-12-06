"""SQLite: eine Datei, jede Zeile gehört einem Nutzer (user_id), damit Freunde später möglich sind."""
import os
import sqlite3
from contextlib import contextmanager

USER = "me"


def db_path():
    return os.environ.get("DB_PATH", "data/app.db")


@contextmanager
def conn():
    p = db_path()
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    c = sqlite3.connect(p)
    try:
        c.execute(
            "CREATE TABLE IF NOT EXISTS journal ("
            "user_id TEXT NOT NULL DEFAULT 'me', day TEXT NOT NULL, item TEXT NOT NULL, "
            "value INTEGER NOT NULL, PRIMARY KEY (user_id, day, item))"
        )
        yield c
        c.commit()
    finally:
        c.close()


def get_journal(day):
    with conn() as c:
        rows = c.execute(
            "SELECT item, value FROM journal WHERE user_id = ? AND day = ?", (USER, day)
        ).fetchall()
    return {item: bool(value) for item, value in rows}


def set_journal(day, item, value):
    with conn() as c:
        c.execute(
            "INSERT INTO journal (user_id, day, item, value) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (user_id, day, item) DO UPDATE SET value = excluded.value",
            (USER, day, item, 1 if value else 0),
        )
