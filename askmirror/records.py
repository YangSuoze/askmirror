"""The journal deliberately has no free-text column or conversation ID."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from .classifier import LABELS

SOURCES = {"codex": "Codex", "claude": "Claude Code"}


def home() -> Path:
    return (
        Path(os.environ.get("ASKMIRROR_HOME") or Path.home() / ".askmirror").expanduser().absolute()
    )


@contextmanager
def database(folder: Path):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "events.sqlite3"
    if path.is_symlink():
        raise ValueError("Refusing to open a symlink as the journal.")
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=0.8)
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY,
                    at TEXT NOT NULL,
                    source TEXT NOT NULL CHECK(source IN ('codex','claude')),
                    label TEXT NOT NULL CHECK(label IN ('question','correction','task','other')),
                    edited INTEGER NOT NULL DEFAULT 0 CHECK(edited IN (0,1))
                )""")
            yield conn
    finally:
        conn.close()


def record(folder: Path, source: str, label: str):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with database(folder) as conn:
        conn.execute(
            "INSERT INTO events(at,source,label) VALUES (?,?,?)", (timestamp, source, label)
        )


def relabel(folder: Path, event_id: int, label: str):
    with database(folder) as conn:
        if not conn.execute(
            "UPDATE events SET label=?, edited=1 WHERE id=?", (label, event_id)
        ).rowcount:
            raise ValueError(f"No such event / 找不到记录 #{event_id}")


def recent(folder: Path, limit: int):
    with database(folder) as conn:
        return conn.execute(
            "SELECT id,at,source,label,edited FROM events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def daily(folder: Path, days=0, source="all"):
    """Group by the calendar date at submission, even across time zone changes."""
    today = date.today()
    start = (today - timedelta(days=days - 1)).isoformat() if days else ""
    with database(folder) as conn:
        rows = conn.execute(
            """
            SELECT substr(at,1,10),source,label,count(*) FROM events
            WHERE at >= ? AND substr(at,1,10) <= ? AND (?='all' OR source=?)
            GROUP BY 1,2,3 ORDER BY 1,2""",
            (start, today.isoformat(), source, source),
        )
        return [list(row) for row in rows]


def summarize(rows):
    counts = dict.fromkeys(LABELS, 0)
    for _, _, label, count in rows:
        counts[label] += count
    teacher = counts["question"] + counts["correction"]
    classified = teacher + counts["task"]
    return {
        **counts,
        "total": sum(counts.values()),
        "classified": classified,
        "teacher": teacher,
        "executor": counts["task"],
        "teacher_pct": int(1000 * teacher / classified + 0.5) / 10 if classified else None,
    }
