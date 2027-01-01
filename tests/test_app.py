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
from contextlib import closing, redirect_stdout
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
        self.server(["question"] * 2)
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
        self.server(["task"] * 2)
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

    def test_status_counts_once_and_does_not_change_either_share(self):
        n = records.record(self.data, "claude")
        records.complete(self.data, n, Decision("status"), False)
        self.assertEqual(records.recent(self.data, 1)[0][3], "status")
        self.assertIsNone(records.summarize(records.daily(self.data))["teacher_pct"])
        for label in ("question", "correction", "task", "status", "other"):
            records.record(self.data, "codex", label, "semantic")
        summary = records.summarize(records.daily(self.data))
        self.assertEqual((summary["status"], summary["total"], summary["classified"]), (2, 6, 3))
        self.assertEqual(summary["teacher_pct"], 66.7)
        self.assertNotIn("review", summary)
        records.relabel(self.data, n, "other")
        self.assertEqual(records.summarize(records.daily(self.data))["other"], 2)
        records.relabel(self.data, n, "status")
        records.complete(self.data, n, Decision("task"), False)
        self.assertEqual(records.summarize(records.daily(self.data))["status"], 2)
        records.relabel(self.data, n, "correction")
        self.assertEqual(records.summarize(records.daily(self.data))["teacher_pct"], 75)

    def test_legacy_unresolved_entries_appear_as_other_and_keep_their_ids(self):
        with records.database(self.data) as db:
            db.execute("""INSERT INTO events(id,at,source,label,method)
                          VALUES(25,'2026-01-02','codex','review','disagree')""")
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("other", "disagree"))
        summary = records.summarize(records.daily(self.data))
        self.assertEqual((summary["other"], summary["total"], summary["classified"]), (1, 1, 0))
        self.assertNotIn("review", summary)
        with self.assertRaises(ValueError):
            records.relabel(self.data, 25, "review")
        records.relabel(self.data, 25, "status")
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("status", "manual"))

    def test_older_client_sees_a_neutral_label_and_can_correct_it(self):
        n = records.record(self.data, "codex", "status", "semantic")
        with closing(sqlite3.connect(self.data / "events.sqlite3")) as conn, conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (3,))
            self.assertEqual(conn.execute("SELECT label FROM events").fetchone(), ("other",))
            conn.execute("UPDATE events SET label='task', method='manual' WHERE id=?", (n,))
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("task", "manual"))
        self.assertEqual(records.summarize(records.daily(self.data))["status"], 0)

    def test_question_cards_preserve_the_answer_and_ignore_heartbeat(self):
        self.server(["status"])
        self.config()

        def send(text):
            event = {"hook_event_name": "UserPromptSubmit", "prompt": text}
            capture("codex", io.StringIO(json.dumps(event)), self.data)

        send("<heartbeat>timer</heartbeat>")
        send(
            '<send_user_message_question_reply>[{"questionItemId":"private-id",'
            '"question":"Can I help?","answer":"Is the draft ready?"}]</send_user_message_question_reply>'
        )
        self.assertEqual(records.summarize(records.daily(self.data))["status"], 1)
        self.assertEqual(len(self.api.calls), 2)
        self.assertNotIn("private-id", json.dumps(self.api.calls))
        self.assertEqual(
            json.loads(self.api.calls[1][1]["messages"][1]["content"]),
            {"previous_turn": {"assistant": "Can I help?"}, "current_user": "Is the draft ready?"},
        )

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
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("other", "unavailable"))
        self.assertIsNone(records.summarize(records.daily(self.data))["teacher_pct"])
        num = records.record(self.data, "codex")
        records.relabel(self.data, num, "task")
        records.complete(self.data, num, Decision("correction"), True)
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("task", "manual"))

    def test_short_session_wait_is_per_client_and_persists(self):
        self.server([])
        self.config()
        with redirect_stdout(io.StringIO()):
            integration.configure("install", "codex", wait=True)
        self.config()
        state = self.config("status")
        self.assertIn("configured  同步 / wait", state)
        self.assertIn("configured  异步 / async", state)
        hook = json.loads(self.codex.read_bytes())["hooks"]["UserPromptSubmit"][0]["hooks"][0]
        self.assertNotIn("async", hook)
        with redirect_stdout(io.StringIO()):
            integration.configure("install", "codex", wait=False)
        self.assertNotIn("同步 / wait", self.config("status"))

    def test_upgrade_semantic_journal_and_record_api_failure(self):
        self.data.mkdir()
        conn = sqlite3.connect(self.data / "events.sqlite3")
        conn.executescript("""
            CREATE TABLE events(id INTEGER PRIMARY KEY, at TEXT, source TEXT, label TEXT,
                method TEXT CHECK(method IN ('processing','semantic','manual')), contextual INTEGER);
            INSERT INTO events VALUES (7,'2026-01-02','claude','question','semantic',1);
            INSERT INTO events VALUES (8,'2026-01-03','codex','task','manual',0);
            PRAGMA user_version = 2;
        """)
        conn.close()
        num = records.record(self.data, "codex")
        records.complete(self.data, num, Decision("other", "limited"), False)
        rows = records.recent(self.data, 3)
        self.assertEqual(num, 9)
        self.assertEqual(rows[0][3:], ("other", "limited", 0))
        self.assertEqual(rows[1], (8, "2026-01-03", "codex", "task", "manual", 0))
        self.assertEqual(rows[2], (7, "2026-01-02", "claude", "question", "semantic", 1))

    def test_api_install_hook_and_switch_back(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        calls = []
        secret = "test-credential-wire-only"
        os.environ["ASKMIRROR_TEST_KEY"] = secret

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                calls.append((self.path, self.headers.get("Authorization"), json.loads(body)))
                if len(calls) > 2:
                    self.send_error(429)
                    return
                label = {"intent": "question"}
                self.send_response(200)
                self.end_headers()
                result = {
                    "choices": [
                        {"message": {"content": json.dumps(label)}, "finish_reason": "stop"}
                    ]
                }
                self.wfile.write(json.dumps(result).encode())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, args=(0.03,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        archive = self.root / "app.pyz"
        archive.write_bytes(integration.build_archive())

        def cli(*args, expected=0):
            process = subprocess.run(
                [sys.executable, str(archive), *args],
                cwd=self.root,
                capture_output=True,
                timeout=10,
                check=False,
            )
            output = process.stdout + process.stderr
            self.assertNotIn(secret.encode(), output)
            self.assertEqual(process.returncode, expected, output)
            return output

        options = (
            "--provider",
            "openai-compatible",
            "--base-url",
            f"http://127.0.0.1:{server.server_port}/v1",
            "--model",
            "mock-model",
            "--key-env",
            "ASKMIRROR_TEST_KEY",
        )
        cli("install", "codex", *options, "--dry-run")
        self.assertFalse(self.data.exists())
        local = self.server(["task"])
        legacy = self.data / "model.json"
        integration.atomic_write(
            legacy, json.dumps({"port": local.port, "context": True, "model": local.model}).encode()
        )
        cli("install", "claude")
        claude_before = self.claude.read_bytes()
        cli("install", "codex", *options)
        self.assertIn(b"openai-compatible", cli("status"))
        self.assertEqual(self.claude.read_bytes(), claude_before)
        self.assertEqual(Settings.load(self.data, "claude"), local)
        self.assertFalse(Settings.load(self.data, "codex").context)
        self.assertEqual(calls, [])

        payload = json.dumps(
            {
                "hook_event_name": "UserPromptSubmit",
                "prompt": "sample-private-prompt",
                "session_id": "sample-session-id",
                "cwd": "sample-working-path",
            }
        )
        self.invoke(self.claude, payload)
        self.assertEqual(calls, [])
        self.invoke(self.codex, payload)
        self.assertEqual(len(calls), 1)
        for path, auth, body in calls:
            self.assertEqual(path, "/v1/chat/completions")
            self.assertEqual(auth, f"Bearer {secret}")
            self.assertEqual(body["response_format"], {"type": "json_object"})
            self.assertIn("sample-private-prompt", body["messages"][1]["content"])
            self.assertNotIn("sample-session-id", json.dumps(body))
            self.assertNotIn("sample-working-path", json.dumps(body))
        self.assertEqual(records.recent(self.data, 1)[0][3:], ("question", "semantic", 0))
        cli("classify", "--source", "codex", "--previous", "hidden", "preview", expected=1)
        self.assertEqual(len(calls), 1)
        self.assertIn(
            b"question",
            cli("classify", "--source", "codex", "--context", "--previous", "hidden", "preview"),
        )
        self.assertIn("hidden", calls[1][2]["messages"][1]["content"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(records.summarize(records.daily(self.data))["total"], 2)

        cli("install", "codex")
        self.invoke(self.codex, payload)
        self.assertEqual(records.recent(self.data, 1)[0][3:], ("other", "limited", 0))
        del os.environ["ASKMIRROR_TEST_KEY"]
        self.invoke(self.codex, payload)
        self.assertEqual(records.recent(self.data, 1)[0][3:], ("other", "no_key", 0))
        self.assertIn(b"ASKMIRROR_TEST_KEY", cli("status", "codex", expected=1))
        self.assertEqual(len(calls), 3)
        cli("report", "--no-open")
        for path in [self.codex, self.claude, *self.data.iterdir()]:
            for value in (
                secret,
                "sample-private-prompt",
                "sample-paraphrase",
                "sample-session-id",
                "sample-working-path",
            ):
                self.assertNotIn(value.encode(), path.read_bytes())
        cli("install", "codex", "--provider", "ollama", "--port", str(local.port))
        self.assertEqual(Settings.load(self.data, "codex"), local)
        cli("uninstall")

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
        run("install", "--port", str(self.server(["question"]).port))
        app.unlink()
        self.invoke(
            self.codex, '{"hook_event_name":"UserPromptSubmit","prompt":"help me understand"}'
        )
        app = self.data / "askmirror.pyz"
        self.assertEqual(json.loads(run("stats", "--json"))["question"], 1)
        run("uninstall")
        self.assertEqual(json.loads(run("stats", "--all", "--json"))["total"], 1)
