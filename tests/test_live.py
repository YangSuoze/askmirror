"""Exercise live updates and loopback access with synthetic local messages."""

import json
import subprocess
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from askmirror import records
from askmirror.cli import render_report
from askmirror.live import LiveServer, launch


class LiveReport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "journal"
        self.env = patch.dict(
            "os.environ",
            {"CODEX_HOME": tmp.name + "/codex", "CLAUDE_CONFIG_DIR": tmp.name + "/claude"},
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.server = LiveServer(
            self.folder, "test-secret", render_report([], False, "zh", live=True).encode()
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("GET", path, headers=headers or {})
            res = conn.getresponse()
            return res.status, dict(res.getheaders()), res.read()
        finally:
            conn.close()

    def test_data_requires_secret_and_is_restricted_to_loopback_origin(self):
        status, headers, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertNotIn(b"test-secret", body)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(self.request("/api/snapshot")[0], 403)
        self.assertEqual(self.request("/api/snapshot", {"X-AskMirror-Token": "wrong"})[0], 403)
        self.assertEqual(
            self.request(
                "/api/snapshot", {"Host": "attacker.example", "X-AskMirror-Token": "test-secret"}
            )[0],
            403,
        )
        self.assertEqual(
            self.request(
                "/api/snapshot",
                {"Origin": "https://attacker.example", "X-AskMirror-Token": "test-secret"},
            )[0],
            403,
        )

    def test_new_record_and_relabel_update_data(self):
        headers = {"X-AskMirror-Token": "test-secret"}
        status, _, data = self.request("/api/snapshot", headers)
        before = json.loads(data)
        self.assertEqual(status, 200)
        self.assertEqual(before["rows"], [])
        same = {**headers, "X-AskMirror-Revision": before["revision"]}
        self.assertEqual(self.request("/api/snapshot", same)[0], 204)
        num = records.record(self.folder, "codex", "question", "semantic")
        after = json.loads(self.request("/api/snapshot", headers)[2])
        self.assertNotEqual(before["revision"], after["revision"])
        self.assertEqual(after["messages"][0][0], num)
        self.assertIsNone(after["messages"][0][4])
        records.relabel(self.folder, num, "task")
        revised = json.loads(self.request("/api/snapshot", headers)[2])
        self.assertNotEqual(after["revision"], revised["revision"])
        self.assertEqual(revised["messages"][0][3], "task")

    def test_transcript_can_arrive_after_record(self):
        headers = {"X-AskMirror-Token": "test-secret"}
        num = records.record(self.folder, "codex", "question", "semantic")
        with patch("askmirror.live.history.report_messages") as fetch:
            fetch.return_value = [[num, "2027-01-01T12:00:00+08:00", "codex", "question", None]]
            before = json.loads(self.request("/api/snapshot", headers)[2])
            fetch.return_value[0][4] = "新消息"
            self.server._last_scan -= 6
            after = json.loads(self.request("/api/snapshot", headers)[2])
        self.assertNotEqual(before["revision"], after["revision"])
        self.assertEqual(after["messages"][0][4], "新消息")

    def test_launch_detached_server_from_installed_entrypoint(self):
        actual_popen = subprocess.Popen
        processes = []

        def tracked(*args, **kwargs):
            kwargs["stderr"] = subprocess.PIPE
            process = actual_popen(*args, **kwargs)
            processes.append(process)
            return process

        with patch("askmirror.live.subprocess.Popen", side_effect=tracked):
            try:
                url = launch(self.folder, 30, "zh")
            except (OSError, ValueError) as exc:
                detail = processes[0].stderr.read().decode(errors="replace") if processes else ""
                raise AssertionError(f"Local report server failed to start: {detail}") from exc
        self.addCleanup(processes[0].stderr.close)
        self.addCleanup(lambda: processes[0].wait(timeout=5))
        self.addCleanup(processes[0].terminate)
        parts = urlsplit(url)
        self.assertEqual(parts.hostname, "127.0.0.1")
        self.assertGreaterEqual(len(parts.fragment), 40)
        conn = HTTPConnection(parts.hostname, parts.port, timeout=5)
        try:
            conn.request("GET", "/api/snapshot", headers={"X-AskMirror-Token": parts.fragment})
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["rows"], [])
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
