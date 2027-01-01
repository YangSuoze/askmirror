import io
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from askmirror import integration, records
from askmirror.classifier import Decision, Settings
from askmirror.cli import capture, render_report
from tests.test_classifier import LocalServer


class Journal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "a user's 问镜"
        self.codex = self.root / "codex" / "hooks.json"
        self.claude = self.root / "claude" / "settings.json"
        env = patch.dict(
            os.environ,
            {
                "ASKMIRROR_HOME": str(self.data),
                "CODEX_HOME": str(self.codex.parent),
                "CLAUDE_CONFIG_DIR": str(self.claude.parent),
                "PYTHONIOENCODING": "utf-8",
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def server(self, outputs):
        self.api = LocalServer(outputs)
        self.addCleanup(self.api.close)
        return self.api.settings

    def config(self, action="install", target="both", dry=False):
        with redirect_stdout(io.StringIO()) as buf:
            integration.configure(
                action, target, dry, getattr(getattr(self, "api", None), "settings", None)
            )
        return buf.getvalue()

    def invoke(self, path, payload):
        doc = json.loads(path.read_text(encoding="utf-8"))
        hook = doc["hooks"]["UserPromptSubmit"][-1]["hooks"][0]
        command = hook["command"]
        # On POSIX exercise actual shell quoting. Windows also tests the
        # underlying argv independently of the user's configured shell.
        proc = subprocess.run(
            shlex.split(command) if os.name == "nt" else ["/bin/sh", "-c", command],
            input=payload.encode(),
            capture_output=True,
            cwd=self.root,
            timeout=10,
            check=False,
        )
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertTrue(hook["async"])

    def test_hook_from_unrelated_directory_and_privacy(self):
        self.server(["question", "teach"] * 2)
        self.config()
        for path in (self.codex, self.claude):
            payload = json.dumps(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "session-secret",
                    "cwd": "/secret-folder",
                    "prompt": "为什么会失败？ private-text-229",
                    "transcript_path": "secret-file",
                },
                ensure_ascii=False,
            )
            self.invoke(path, payload)
        rows = records.daily(self.data)
        self.assertEqual(records.summarize(rows)["question"], 2)
        self.assertEqual({r[1] for r in rows}, {"codex", "claude"})
        storage = (self.data / "events.sqlite3").read_bytes()
        page = render_report(rows, False, "zh").encode()
        for marker in (b"private-text-229", b"session-secret", b"secret-folder", b"secret-file"):
            self.assertNotIn(marker, storage)
            self.assertNotIn(marker, page)
        self.assertNotIn(records.recent(self.data, 1)[0][1].encode(), page)

    def test_ignored_events_and_fail_open(self):
        self.config()
        for bad in (
            "bad json",
            "null",
            "{}",
            '{"prompt":"go","hook_event_name":"Stop"}',
            '{"prompt":" ","hook_event_name":"UserPromptSubmit"}',
            '{"prompt":"test","hook_event_name":"UserPromptSubmit","agent_id":"a"}',
        ):
            self.invoke(self.codex, bad)
        self.assertFalse((self.data / "events.sqlite3").exists())
        (self.data / "events.sqlite3").mkdir()
        self.invoke(self.codex, '{"prompt":"test","hook_event_name":"UserPromptSubmit"}')

    def test_merge_idempotence_and_removal(self):
        external = {"hooks": [{"type": "command", "command": "other askmirror"}]}
        original = {"extra": "保留", "hooks": {"Stop": [external], "UserPromptSubmit": [external]}}
        self.claude.parent.mkdir()
        self.claude.write_text(json.dumps(original), encoding="utf-8")
        self.config(target="claude")
        self.assertFalse(self.codex.exists())
        self.assertIn("configured", self.config("status"))
        once = self.claude.read_bytes()
        self.config(target="claude")
        self.assertEqual(once, self.claude.read_bytes())
        self.assertEqual(len(json.loads(once)["hooks"]["UserPromptSubmit"]), 2)
        self.config("uninstall")
        self.config("uninstall")
        self.assertEqual(json.loads(self.claude.read_bytes()), original)

    def test_no_modifications_on_invalid_input_or_preview(self):
        self.config(dry=True)
        self.assertFalse(any(self.root.iterdir()))
        self.claude.parent.mkdir()
        for invalid in (
            b"oops",
            b'{"a":1,"a":2}',
            b'{"hooks":[]}',
            b'{"hooks":{"UserPromptSubmit":1}}',
        ):
            self.claude.write_bytes(invalid)
            with self.assertRaises(ValueError):
                self.config()
            self.assertEqual(self.claude.read_bytes(), invalid)
            self.assertFalse(self.codex.exists())
            self.assertFalse(self.data.exists())

    def test_retains_repeated_identical_submissions_and_can_relabel(self):
        self.server(["task", "execute"] * 2)
        self.config()
        for _ in range(2):
            capture(
                "codex",
                io.StringIO('{"hook_event_name":"UserPromptSubmit","prompt":"继续"}'),
                self.data,
            )
        records.relabel(self.data, 1, "correction")
        self.assertEqual(records.recent(self.data, 2)[1][3:5], ("correction", "manual"))
        with self.assertRaises(ValueError):
            records.relabel(self.data, 78, "other")
        with self.assertRaises(ValueError):
            records.relabel(self.data, 1, "private input")
        self.assertEqual(records.summarize(records.daily(self.data))["teacher_pct"], 50.0)

    def test_day_filter_and_other_denominator(self):
        self.assertIsNone(records.summarize([])["teacher_pct"])
        records.record(self.data, "claude", "other", "semantic")
        self.assertIsNone(records.summarize(records.daily(self.data))["teacher_pct"])
        for label in ["question", "correction", "task"]:
            records.record(self.data, "codex", label, "semantic")
        with records.database(self.data) as conn:
            for ago in (6, 7):
                day = (date.today() - timedelta(days=ago)).isoformat()
                conn.execute(
                    "INSERT INTO events(at,source,label,method) VALUES (?,'claude','task','semantic')",
                    (day + "T23:59:59-07:00",),
                )
        self.assertEqual(records.summarize(records.daily(self.data, 1))["teacher_pct"], 66.7)
        self.assertEqual(records.summarize(records.daily(self.data, 7))["task"], 2)
        self.assertEqual(records.summarize(records.daily(self.data, 0, "claude"))["total"], 3)

    def test_concurrent_submissions(self):
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(
                pool.map(
                    lambda _: records.record(self.data, "claude", "task", "semantic"), range(25)
                )
            )
        self.assertEqual(records.summarize(records.daily(self.data))["task"], 25)

    def test_old_automatic_labels_remain_available_but_separate(self):
        self.data.mkdir()
        conn = sqlite3.connect(self.data / "events.sqlite3")
        conn.execute(
            "CREATE TABLE events(id INTEGER PRIMARY KEY,at TEXT,source TEXT,label TEXT,edited INTEGER)"
        )
        conn.executemany(
            "INSERT INTO events(at,source,label,edited) VALUES ('2025-01-02','codex',?,?)",
            [("question", 0), ("task", 1)],
        )
        conn.commit()
        conn.close()
        result = records.summarize(records.daily(self.data))
        self.assertEqual(
            (result["legacy_excluded"], result["total"], result["teacher_pct"]), (1, 1, 0)
        )
        self.assertEqual(records.recent(self.data, 3)[1][3:5], ("question", "legacy"))
        records.relabel(self.data, 1, "correction")
        self.assertEqual(records.summarize(records.daily(self.data))["teacher_pct"], 50)

    def test_model_failure_and_manual_edit(self):
        config = self.server([])
        self.api.close()
        integration.atomic_write(self.data / "model.json", Settings(port=config.port).dump())
        capture(
            "claude",
            io.StringIO('{"hook_event_name":"UserPromptSubmit","prompt":"do this"}'),
            self.data,
        )
        self.assertEqual(records.recent(self.data, 1, True)[0][3:5], ("review", "unavailable"))
        self.assertIsNone(records.summarize(records.daily(self.data))["teacher_pct"])
        num = records.record(self.data, "codex")
        records.relabel(self.data, num, "task")
        records.complete(self.data, num, Decision("correction"), True)
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("task", "manual"))

    def test_portable_archive_and_demo(self):
        app = self.root / "portable.pyz"
        app.write_bytes(integration.build_archive())

        def run(*args):
            return subprocess.run(
                [sys.executable, str(app), *args],
                cwd=self.root,
                capture_output=True,
                check=True,
                timeout=10,
            ).stdout

        run("report", "--demo", "--no-open", "--lang", "en")
        self.assertFalse((self.data / "events.sqlite3").exists())
        self.assertIn('"demo":true', (self.data / "demo.html").read_text(encoding="utf-8"))
        run("install", "--port", str(self.server(["question", "teach"]).port))
        app.unlink()
        self.invoke(
            self.codex, '{"hook_event_name":"UserPromptSubmit","prompt":"help me understand"}'
        )
        app = self.data / "askmirror.pyz"
        self.assertEqual(json.loads(run("stats", "--json"))["question"], 1)
        run("uninstall")
        self.assertEqual(json.loads(run("stats", "--all", "--json"))["total"], 1)
