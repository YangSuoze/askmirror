"""Private SQLite journal. No conversation text, session ID or file path columns."""

import hashlib
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from .classifier import LABELS, REASONS

SOURCES = {"codex": "Codex", "claude": "Claude Code"}


def _stored(label):
    # v3 clients can still open the journal. They see progress checks as neutral.
    if label not in LABELS:
        raise ValueError("Invalid label")
    return "other" if label == "status" else label


def _mark_status(conn, num, label):
    if label == "status":
        conn.execute("INSERT INTO status_checks(event_id) VALUES (?)", (num,))


def _status_schema(conn):
    # Keep the existing events table, its CHECK constraints, IDs and foreign keys.
    # A relabel from any client must discard the old subtype.
    conn.execute("""CREATE TABLE IF NOT EXISTS status_checks (
                    event_id INTEGER PRIMARY KEY REFERENCES events(id))""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS clear_status_on_edit
                    AFTER UPDATE OF label ON events BEGIN
                    DELETE FROM status_checks WHERE event_id=NEW.id;
                    END""")
    conn.execute("""CREATE VIEW IF NOT EXISTS classified_entries AS
                    SELECT id,at,source,method,contextual,
                        CASE WHEN s.event_id IS NOT NULL THEN 'status'
                             WHEN e.label='review' THEN 'other' ELSE e.label END AS label
                    FROM events e LEFT JOIN status_checks s ON s.event_id=e.id""")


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
            label TEXT NOT NULL CHECK(label IN ('question','correction','task','other','review')),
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
            _status_schema(conn)
            yield conn
    finally:
        conn.close()


def session_hint(session, num):
    """Bind a live row to its session without a stable cross-message session identifier."""
    return hashlib.sha256(f"{num}/{session}".encode("utf-8", "surrogatepass")).digest()


def record(folder, source, label="other", method="processing", *, session=None):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with database(folder) as conn:
        num = conn.execute(
            "INSERT INTO events(at,source,label,method) VALUES (?,?,?,?)",
            (timestamp, source, _stored(label), method),
        ).lastrowid
        _mark_status(conn, num, label)
        if isinstance(session, str) and session:
            conn.execute("""CREATE TABLE IF NOT EXISTS live_hints (
                         event_id INTEGER PRIMARY KEY REFERENCES events(id), hint BLOB NOT NULL)""")
            conn.execute("INSERT INTO live_hints VALUES (?,?)", (num, session_hint(session, num)))
        return num


def complete(folder, event_id, decision, contextual):
    # A manual edit made while inference is in flight always wins.
    with database(folder) as conn:
        changed = conn.execute(
            """UPDATE events SET label=?,method=?,contextual=?
                       WHERE id=? AND method='processing'""",
            (_stored(decision.label), decision.reason, int(contextual), event_id),
        ).rowcount
        if changed:
            _mark_status(conn, event_id, decision.label)


def relabel(folder, event_id, label):
    with database(folder) as conn:
        if not conn.execute(
            "UPDATE events SET label=?, method='manual' WHERE id=?", (_stored(label), event_id)
        ).rowcount:
            raise ValueError(f"No such event / 找不到记录 #{event_id}")
        _mark_status(conn, event_id, label)


def recent(folder, limit):
    with database(folder) as conn:
        return conn.execute(
            """SELECT id,at,source,label,method,contextual FROM classified_entries
                             ORDER BY julianday(at) DESC, id DESC LIMIT ?""",
            (limit,),
        ).fetchall()


def daily(folder: Path, days=0, source="all"):
    today = date.today()
    start = (today - timedelta(days=days - 1)).isoformat() if days else ""
    with database(folder) as conn:
        rows = conn.execute(
            """
            SELECT substr(at,1,10),source,CASE WHEN method='legacy' THEN 'legacy' ELSE label END,count(*)
            FROM classified_entries WHERE at >= ? AND substr(at,1,10) <= ? AND (?='all' OR source=?)
            GROUP BY 1,2,3 ORDER BY 1,2""",
            (start, today.isoformat(), source, source),
        )
        return [list(row) for row in rows]


def summarize(rows):
    counts = dict.fromkeys(LABELS, 0)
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


def history_index(folder):
    """Read without creating a data directory or upgrading an old journal on preview."""
    path = folder / "events.sqlite3"
    if path.is_symlink():
        raise ValueError("Refusing to open a symlink as the journal.")
    if not path.exists():
        return set(), []
    conn = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)
    try:
        conn.execute("BEGIN")
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "events" not in tables:
            return set(), []
        seen = set()
        query = "SELECT id,source,at,NULL FROM events"
        if "live_hints" in tables:
            query = "SELECT id,source,at,hint FROM events LEFT JOIN live_hints ON id=event_id"
        if "history_keys" in tables:
            seen = {r[0] for r in conn.execute("SELECT token FROM history_keys")}
            query += " WHERE id NOT IN (SELECT event_id FROM history_keys)"
        return seen, conn.execute(query).fetchall()
    finally:
        conn.close()


def link_history(folder, matches):
    # Additive so an existing v3 hook can keep working throughout an upgrade.
    with database(folder) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS history_keys (
                        token BLOB PRIMARY KEY NOT NULL,
                        event_id INTEGER UNIQUE NOT NULL REFERENCES events(id))""")
        conn.executemany("INSERT OR IGNORE INTO history_keys VALUES (?,?)", matches)


def save_history(folder, token, at, source, decision, contextual):
    """Commit identity and classification together. Interrupted imports can resume."""
    with database(folder) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM history_keys WHERE token=?", (token,)).fetchone():
            return False
        num = conn.execute(
            "INSERT INTO events(at,source,label,method,contextual) VALUES (?,?,?,?,?)",
            (at, source, _stored(decision.label), decision.reason, int(contextual)),
        ).lastrowid
        _mark_status(conn, num, decision.label)
        conn.execute("INSERT INTO history_keys VALUES (?,?)", (token, num))
        return True
