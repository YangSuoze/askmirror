"""Offline integration tests using synthetic transcripts and loopback inference."""

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from askmirror import cli, history, integration, records
from askmirror.classifier import Decision
from askmirror.providers import ModelError, Settings
from tests.test_classifier import LocalServer


def ago(days=1, seconds=0):
    dt = datetime.now(timezone.utc) - timedelta(days=days, seconds=seconds)
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def codex(text, when=None, kind="user_message"):
    return {
        "timestamp": when or ago(),
        "type": "event_msg",
        "payload": {"type": kind, "message": text},
    }


def claude(content, uid, when=None, role="user", **fields):
    return {
        "timestamp": when or ago(),
        "sessionId": "private-session",
        "uuid": uid,
        "type": role,
        "message": {"role": role, "content": content},
        **fields,
    }


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


class History(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        self.data = root / "my 问镜"
        self.cx = root / "cx" / "sessions" / "2026" / "01" / "01" / "rollout-test.jsonl"
        self.cc = root / "cc" / "projects" / "private-project" / "private-session.jsonl"
        env = patch.dict(
            os.environ,
            {
                "CODEX_HOME": str(root / "cx"),
                "CLAUDE_CONFIG_DIR": str(root / "cc"),
                "ASKMIRROR_HOME": str(self.data),
                "PYTHONIOENCODING": "utf-8",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.profiles = dict.fromkeys(records.SOURCES, Settings())

    def invoke(self, *argv, status=0, tty=False, answer=""):
        buf = io.StringIO()
        with (
            patch.object(sys, "argv", ["askmirror", *argv]),
            patch.object(sys, "stdin", io.StringIO(answer)) as stream,
            redirect_stdout(buf),
            redirect_stderr(buf),
        ):
            stream.isatty = lambda: tty
            self.assertEqual(cli.main(), status, buf.getvalue())
        return buf.getvalue()

    def test_transcript_filters_archives_and_context(self):
        when = ago()
        write(
            self.cx,
            {"type": "session_meta", "payload": {"id": "test", "source": "cli"}},
            {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "private-system"}],
                },
            },
            codex("earlier", ago(45)),
            codex("explanation", ago(44), "agent_message"),
            codex("private-tool", kind="tool_output"),
            codex("first", when),
            codex("first", when),
            codex("wrong date", "invalid"),
            codex("future", ago(-2)),
            codex("    "),
        )
        archive = self.root / "cx" / "archived_sessions"
        write(
            archive / "copy.jsonl",
            {"type": "session_meta", "payload": {"id": "test"}},
            codex("first", when),
        )
        write(archive / "second.jsonl", codex("archived"))
        write(
            archive / "child.jsonl",
            {"type": "session_meta", "payload": {"source": {"subagent": {"thread_spawn": {}}}}},
            codex("private"),
        )
        write(
            archive / "fork.jsonl",
            {
                "type": "session_meta",
                "payload": {"id": "fork", "forked_from_id": "test", "timestamp": ago(2)},
            },
            codex("copied", ago(4)),
            codex("forked"),
        )
        write(
            self.cc,
            claude("old", "prev", ago(34)),
            claude(
                [{"type": "thinking", "text": "private"}, {"type": "text", "text": "answer"}],
                "assistant",
                ago(33),
                "assistant",
            ),
            claude([{"type": "tool_result", "content": "private"}], "tool"),
            claude("private", "side", isSidechain=True),
            claude("private", "meta", isMeta=True),
            claude("private", "summary", isCompactSummary=True),
            claude("private", "wrong", sessionId="another"),
            claude("<local-command-stdout>private</local-command-stdout>", "command"),
            claude(
                [
                    {"type": "image", "source": {}},
                    {"type": "text", "text": "hello"},
                    {"type": "text", "text": "there"},
                ],
                "uid",
            ),
            claude("copy", "uid"),
        )
        write(
            self.cc.with_name("agent-person.jsonl"),
            claude("private", "noise", sessionId="agent-person"),
        )
        write(
            self.cc.parent / "private-session" / "subagents" / "private-session.jsonl",
            claude("private", "agent"),
        )
        with self.cc.open("ab") as stream:
            stream.write(b"\xff\n{partial}\n")
        plan = history.scan(self.data, self.profiles, 7)
        self.assertCountEqual(
            [p.text for p in plan.pending], ["first", "first", "archived", "forked", "hello\nthere"]
        )
        self.assertEqual(plan.invalid, 3)
        self.assertEqual(plan.skipped, {"codex": 1, "claude": 1})
        self.assertEqual(
            next(p.previous for p in plan.pending if p.source == "claude"),
            {"user": "old", "assistant": "answer"},
        )
        self.assertIn(
            {"user": "earlier", "assistant": "explanation"}, [p.previous for p in plan.pending]
        )
        self.assertTrue(
            all(
                not p.previous
                for p in history.scan(self.data, {"claude": Settings(context=False)}, 0).pending
            )
        )

    def test_completed_items_and_status_survive_reimport(self):
        when = ago()

        def completed(kind, text, uid, turn):
            return {
                "type": "event_msg",
                "timestamp": when,
                "payload": {
                    "type": "item_completed",
                    "turn_id": turn,
                    "item": {
                        "type": kind,
                        "id": uid,
                        "content": [
                            {"type": "Text" if kind == "AgentMessage" else "text", "text": text}
                        ],
                    },
                },
            }

        write(
            self.cx,
            completed("AgentMessage", "I am preparing the report.", "a", "prev"),
            completed("UserMessage", "Ready yet?", "u", "turn"),
            completed("UserMessage", "Ready yet?", "u", "turn"),
            {
                "type": "event_msg",
                "timestamp": when,
                "payload": {"type": "user_message", "turn_id": "turn", "message": "Ready yet?"},
            },
            completed("UserMessage", "<heartbeat>ignored</heartbeat>", "bot", "turn2"),
            completed("UserMessage", "Ready yet?", "u2", "turn3"),
        )
        with patch("askmirror.history.classify", return_value=Decision("status")) as infer:
            self.invoke("import", "codex", "--no-open")
            self.invoke("import", "codex", "--no-open")
            self.assertEqual(infer.call_count, 2)
            self.assertIn(
                {"assistant": "I am preparing the report."},
                [call.args[2] for call in infer.call_args_list],
            )
        counts = records.summarize(records.daily(self.data))
        self.assertEqual((counts["status"], counts["total"], counts["classified"]), (2, 2, 0))

    def test_preview_never_writes_or_sends(self):
        write(self.cc, claude("private", "u"))
        write(self.cx, codex("private"), codex("a" * 8000))
        with patch("askmirror.history.classify") as infer:
            for command in (["install", "both", "--history", "7"], ["import", "both"]):
                out = self.invoke(*command, "--provider", "openai", "--dry-run")
                self.assertEqual(out.count("requests 1\n"), 2)
                self.assertEqual(out.count("output 12\n"), 2)
                self.assertEqual(out.count("estimate USD"), 2)
                self.assertNotIn("private", out)
                self.assertFalse(self.data.exists())
            self.assertFalse((self.root / "cx" / "hooks.json").exists())
            self.assertIn("--allow-api", self.invoke("import", "--provider", "openai", status=1))
            self.assertIn(
                "cancelled",
                self.invoke("import", "--provider", "anthropic", tty=True, answer="n\n"),
            )
            self.assertFalse((self.data / "events.sqlite3").exists())
            infer.assert_not_called()

    def test_preview_charges_for_each_eligible_message_once(self):
        write(self.cx, codex("a"), codex("b"), codex("c"), codex("长" * 3000))
        out = self.invoke(
            "import", "codex", "--dry-run", "--provider", "openai", "--price", "0", "10"
        )
        self.assertIn("requests 3\n", out)
        self.assertIn("too long for inference 1", out)
        self.assertIn("output 36\n", out)
        self.assertIn("estimate USD 0.00036 ", out)

    def test_confirmed_api_and_overrides(self):
        write(self.cc, claude("prompt", "u"))
        with patch("askmirror.history.classify", return_value=Decision("question")) as infer:
            out = self.invoke(
                "import",
                "claude",
                "--no-open",
                "--provider",
                "openai-compatible",
                "--base-url",
                "https://example.com/v1",
                "--model",
                "custom",
                "--price",
                "3",
                "6",
                tty=True,
                answer="yes\n",
            )
            self.assertIn("estimate USD", out)
            self.assertIn("https://example.com/v1", out)
            self.assertEqual(infer.call_count, 1)
            self.assertFalse(infer.call_args.args[1].context)
            self.assertFalse((self.data / "model-claude.json").exists())
            write(self.cx, codex("abc"))
            self.invoke("import", "codex", "--no-open", "--provider", "openai", "--allow-api")
            self.assertEqual(infer.call_count, 2)

    def test_first_install_archive_and_reimport(self):
        server = LocalServer(["question", "task", "correction"])
        self.addCleanup(server.close)
        write(self.cx, codex("private-one", ago(4)))
        write(self.cc, claude("private-two", "private-uuid", ago(13)))
        archive = self.root / "portable.pyz"
        archive.write_bytes(integration.build_archive())

        def run(*args):
            p = subprocess.run(
                [sys.executable, str(archive), *args, "--no-open"],
                check=False,
                cwd=self.root,
                capture_output=True,
                timeout=15,
                stdin=subprocess.DEVNULL,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertNotIn(b"private-one", p.stdout)
            return p.stdout

        run("install", "both", "--history", "30", "--port", str(server.settings.port))
        self.assertEqual(len(server.calls), 6)
        html = (self.data / "report.html").read_text(encoding="utf-8")
        payload = json.loads(html.split("const data = ", 1)[1].split(";", 1)[0])
        self.assertFalse(payload["demo"])
        self.assertEqual(payload["days"], 30)
        self.assertEqual(records.summarize(payload["rows"])["total"], 2)
        num = records.recent(self.data, 1)[0][0]
        records.relabel(self.data, num, "other")
        run("import", "--all")
        self.assertEqual(len(server.calls), 6)
        with self.cc.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(claude("private-new", "u2", ago(25))) + "\n")
        run("import", "claude", "--all")
        self.assertEqual(len(server.calls), 8)
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("other", "manual"))
        self.assertEqual(records.summarize(records.daily(self.data))["total"], 3)
        page = (self.data / "report.html").read_text(encoding="utf-8")
        payload = json.loads(page.split("const data = ", 1)[1].split(";", 1)[0])
        self.assertEqual(
            {row[4] for row in payload["messages"]}, {"private-one", "private-two", "private-new"}
        )
        for file in self.data.iterdir():
            if file.name == "report.html":
                continue
            for secret in (
                b"private-one",
                b"private-two",
                b"private-session",
                b"private-uuid",
                b"private-project",
                b"private-new",
            ):
                self.assertNotIn(secret, file.read_bytes())

    def test_report_matches_live_session_and_marks_missing(self):
        num = records.record(self.data, "codex", "task", "semantic", session="test")
        when = records.recent(self.data, 1)[0][1]
        missing = records.record(self.data, "claude", "other", "semantic")
        write(
            self.cx,
            {"type": "session_meta", "payload": {"id": "test", "source": "cli"}},
            codex("live message", when),
        )
        result = {entry[0]: entry for entry in history.report_messages(self.data)}
        self.assertEqual(result[num][1:5], [when, "codex", "task", "live message"])
        self.assertIsNone(result[missing][4])

    def test_overlap_with_live_hook_one_to_one(self):
        num = records.record(self.data, "codex", "task", "semantic")
        records.relabel(self.data, num, "correction")
        when = records.recent(self.data, 1)[0][1]
        write(self.cx, codex("again", when), codex("again", when))
        write(self.cc, claude("again", "u", when))
        with patch("askmirror.history.classify", return_value=Decision("task")) as infer:
            self.invoke("import", "--no-open")
            self.invoke("import", "--all", "--no-open")
            self.assertEqual(infer.call_count, 2)
        summary = records.summarize(records.daily(self.data))
        self.assertEqual((summary["total"], summary["correction"]), (3, 1))

    def test_live_hook_matches_same_session_even_when_times_collide(self):
        payload = {"hook_event_name": "UserPromptSubmit", "prompt": "mine", "session_id": "test"}
        with patch("askmirror.cli.classify", return_value=Decision("task")):
            cli.capture("codex", io.StringIO(json.dumps(payload)), self.data)
        when = records.recent(self.data, 1)[0][1]
        write(self.cx, {"type": "session_meta", "payload": {"id": "test"}}, codex("mine", when))
        write(self.cx.with_name("a.jsonl"), codex("different", when))
        with patch("askmirror.history.classify", return_value=Decision("question")) as infer:
            self.invoke("import", "--no-open")
            self.invoke("import", "--all", "--no-open")
            self.assertEqual(infer.call_count, 1)
            self.assertEqual(infer.call_args.args[0], "different")
        self.assertEqual(records.summarize(records.daily(self.data))["total"], 2)

    def test_import_wire_data_uses_separate_profiles_and_no_credentials_on_preview(self):
        from tests.test_providers import message, response

        write(
            self.cx,
            codex("outside-window", ago(9)),
            codex("previous-codex", ago(8), "agent_message"),
            codex("codex-only", ago(1)),
        )
        write(
            self.cc,
            claude("previous-claude", "a", ago(3), "assistant"),
            claude("claude-only", "b", ago(2)),
        )
        for source, provider in [("codex", "openai"), ("claude", "anthropic")]:
            integration.atomic_write(
                self.data / f"model-{source}.json", Settings(provider=provider).dump()
            )
        calls = []

        def request(settings, route, body):
            calls.append((route, json.dumps(body)))
            wrap = response if route == "/responses" else message
            label = {"intent": "question"}
            return wrap(json.dumps(label))

        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "fake", "ANTHROPIC_API_KEY": "fake"}),
            patch("askmirror.providers._request", side_effect=request),
        ):
            self.invoke("import", "--dry-run")
            self.assertFalse(calls)
            self.invoke("import", "--allow-api", "--no-open")
            self.invoke("import", "--allow-api", "--no-open")
        self.assertCountEqual([route for route, _ in calls], ["/responses", "/messages"])
        for route, body in calls:
            self.assertNotIn("previous-", body)
            self.assertNotIn("outside-window", body)
            self.assertNotIn("private-session", body)
            self.assertEqual("codex-only" in body, route == "/responses")
            self.assertEqual("claude-only" in body, route == "/messages")

    def test_too_long_import_is_other_without_api_calls(self):
        write(self.cc, claude("字" * 3000, "long"))
        with patch("askmirror.providers._request") as request:
            self.invoke("import", "--no-open", "--provider", "openai")
            request.assert_not_called()
        self.assertEqual(records.recent(self.data, 1)[0][3:5], ("other", "too_long"))

    def test_resume_after_service_failure_and_limit(self):
        write(self.cx, *(codex(str(i), ago(i)) for i in [70, 12, 5, 1]))
        with patch(
            "askmirror.history.classify", side_effect=[Decision("task"), ModelError("limited")]
        ) as infer:
            out = self.invoke("import", "codex", "--all", "--no-open", status=1)
            self.assertIn("Saved 1/4", out)
            self.assertEqual(infer.call_count, 2)
        with patch("askmirror.history.classify", return_value=Decision("question")) as infer:
            self.invoke("import", "codex", "--days", "30", "--limit", "1", "--no-open")
            self.assertEqual(infer.call_args.args[0], "5")
            self.invoke("import", "--all", "--no-open")
            self.assertEqual(infer.call_count, 3)
        self.assertEqual(records.summarize(records.daily(self.data, 7))["total"], 2)

    def test_range_offset_stale_and_no_messages(self):
        self.assertIn("No history", self.invoke("import", "--no-open"))
        old = (date.today() - timedelta(days=120)).isoformat()
        html = cli.render_report([[old, "codex", "task", 1]], False, "en", 90)
        self.assertIn('"offset":120', html)
        self.assertIn('"days":90', html)
        date_text = "2025-08-02T00:00:00.123456789+09:00"
        self.assertEqual(
            history.timestamp(date_text).astimezone(timezone.utc).isoformat(),
            "2025-08-01T15:00:00.123456+00:00",
        )
        self.assertEqual(
            history.timestamp("2025-08-01T15:00:00.123456Z"), history.timestamp(date_text)
        )

    def test_install_interactive_and_skip(self):
        args = cli.parser().parse_args(["install", "codex"])
        for answer, result in [("7", "7"), ("", "7"), ("skip", "skip"), ("all", "all")]:
            with (
                patch("sys.stdin.isatty", return_value=True),
                patch("builtins.input", return_value=answer),
            ):
                self.assertEqual(cli.choose_history(args, ["codex"]), result)
        with patch("sys.stdin.isatty", return_value=False):
            self.assertEqual(cli.choose_history(args, ["codex"]), "skip")

    def test_dry_run_does_not_upgrade_journal_and_lock_exclusion(self):
        self.data.mkdir()
        path = self.data / "events.sqlite3"
        with sqlite3.connect(path) as conn:
            conn.execute(
                "CREATE TABLE events(id INTEGER PRIMARY KEY,at TEXT,source TEXT,label TEXT,edited INTEGER)"
            )
        conn.close()
        before = path.read_bytes()
        self.invoke("import", "--dry-run")
        self.assertEqual(path.read_bytes(), before)
        with history.import_lock(self.data):
            self.assertIn("Another import", self.invoke("import", "--no-open", status=1))

    @unittest.skipIf(os.name == "nt", "symlink privileges vary")
    def test_skip_symlinks(self):
        private = self.root / "elsewhere" / "session.jsonl"
        write(private, codex("secret"))
        self.cx.parent.mkdir(parents=True)
        self.cx.symlink_to(private)
        (self.cx.parent / "link").symlink_to(private.parent, target_is_directory=True)
        self.assertEqual(history.scan(self.data, self.profiles, 0).pending, [])
