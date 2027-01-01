"""Private SQLite journal. No conversation text, session ID or file path columns."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from .classifier import ALL_LABELS, LABELS, REASONS

SOURCES = {"codex": "Codex", "claude": "Claude Code"}


def home() -> Path:
    return (
        Path(os.environ.get("ASKMIRROR_HOME") or Path.home() / ".askmirror").expanduser().absolute()
    )


def _initialize(conn):
    if conn.execute("PRAGMA user_version").fetchone()[0] == 3:
        return
    conn.execute("BEGIN IMMEDIATE")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == 3:
        return
    if version not in (0, 2):
        raise ValueError("Unsupported AskMirror database version.")
    old = conn.execute("PRAGMA table_info(events)").fetchall()
    if old:
        expected = ["id", "at", "source", "label"]
        expected.extend(["method", "contextual"] if version == 2 else ["edited"])
        if [r[1] for r in old] != expected:
            raise ValueError("Unknown AskMirror table. Aborting upgrade.")
        conn.execute("ALTER TABLE events RENAME TO events_old")
    conn.execute(f"""
        CREATE TABLE events (
            id INTEGER PRIMARY KEY,
            at TEXT NOT NULL,
            source TEXT NOT NULL CHECK(source IN ('codex','claude')),
            label TEXT NOT NULL CHECK(label IN {ALL_LABELS}),
            method TEXT NOT NULL CHECK(method IN {tuple(REASONS)}),
            contextual INTEGER NOT NULL DEFAULT 0 CHECK(contextual IN (0,1))
        )""")
    if old and version == 2:
        # v2 restricts method with a CHECK list. Preserve all IDs and existing decisions.
        conn.execute("""INSERT INTO events(id,at,source,label,method,contextual)
                        SELECT id,at,source,label,method,contextual FROM events_old""")
    elif old:
        conn.execute("""INSERT INTO events(id,at,source,label,method)
                       SELECT id,at,source,label,CASE edited WHEN 1 THEN 'manual' ELSE 'legacy' END
                       FROM events_old""")
    if old:
        conn.execute("DROP TABLE events_old")
    conn.execute("PRAGMA user_version=3")


@contextmanager
def database(folder: Path):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "events.sqlite3"
    if path.is_symlink():
        raise ValueError("Refusing to open a symlink as the journal.")
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=1.5)
    try:
        with conn:
            _initialize(conn)
            yield conn
    finally:
        conn.close()


def record(folder, source, label="review", method="processing"):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with database(folder) as conn:
        return conn.execute(
            "INSERT INTO events(at,source,label,method) VALUES (?,?,?,?)",
            (timestamp, source, label, method),
        ).lastrowid


def complete(folder, event_id, decision, contextual):
    # A manual edit made while inference is in flight always wins.
    with database(folder) as conn:
        conn.execute(
            """UPDATE events SET label=?,method=?,contextual=?
                       WHERE id=? AND method='processing'""",
            (decision.label, decision.reason, int(contextual), event_id),
        )


def relabel(folder, event_id, label):
    if label not in LABELS:
        raise ValueError("Invalid label")
    with database(folder) as conn:
        if not conn.execute(
            "UPDATE events SET label=?, method='manual' WHERE id=?", (label, event_id)
        ).rowcount:
            raise ValueError(f"No such event / 找不到记录 #{event_id}")


def recent(folder, limit, review=False):
    with database(folder) as conn:
        return conn.execute(
            """SELECT id,at,source,label,method,contextual FROM events
                             WHERE (?=0 OR label='review') ORDER BY id DESC LIMIT ?""",
            (int(review), limit),
        ).fetchall()


def daily(folder: Path, days=0, source="all"):
    today = date.today()
    start = (today - timedelta(days=days - 1)).isoformat() if days else ""
    with database(folder) as conn:
        rows = conn.execute(
            """
            SELECT substr(at,1,10),source,CASE WHEN method='legacy' THEN 'legacy' ELSE label END,count(*)
            FROM events WHERE at >= ? AND substr(at,1,10) <= ? AND (?='all' OR source=?)
            GROUP BY 1,2,3 ORDER BY 1,2""",
            (start, today.isoformat(), source, source),
        )
        return [list(row) for row in rows]


def summarize(rows):
    counts = dict.fromkeys(ALL_LABELS, 0)
    excluded = 0
    for _, _, label, count in rows:
        if label == "legacy":
            excluded += count
        else:
            counts[label] += count
    teacher = counts["question"] + counts["correction"]
    classified = teacher + counts["task"]
    return {
        **counts,
        "total": sum(counts.values()),
        "legacy_excluded": excluded,
        "classified": classified,
        "teacher": teacher,
        "executor": counts["task"],
        "teacher_pct": int(1000 * teacher / classified + 0.5) / 10 if classified else None,
    }
