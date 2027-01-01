"""Private, loopback-only live report. Snapshots remain available separately."""

import hashlib
import json
import os
import queue
import secrets
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import history, records


class LiveServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, folder, token, page):
        self.folder = folder
        self.token = token
        self.page = page
        self.last_request = time.monotonic()
        self._lock = threading.Lock()
        self._revision = None
        self._data = None
        self._content_revision = None
        self._retry_until = 0
        self._last_scan = 0
        super().__init__(("127.0.0.1", 0), Handler)

    def snapshot(self):
        with self._lock:
            db = self.folder / "events.sqlite3"

            def stamp(path):
                try:
                    st = path.stat()
                    return st.st_mtime_ns, st.st_size
                except FileNotFoundError:
                    return None

            signature = (stamp(db), stamp(Path(str(db) + "-wal")), date.today().isoformat())
            now = time.monotonic()
            changed = signature != self._revision
            if changed or (now < self._retry_until and now - self._last_scan >= 5):
                if changed:
                    self._retry_until = now + 30
                rows = records.daily(self.folder)
                messages = history.report_messages(self.folder)
                body = {"today": date.today().isoformat(), "rows": rows, "messages": messages}
                revision = hashlib.sha256(json.dumps(body, ensure_ascii=False).encode()).hexdigest()
                body["revision"] = revision
                body["time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._data = json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode()
                self._content_revision = revision
                self._revision = signature
                self._last_scan = now
            return self._data, self._content_revision


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != host or (origin and origin != "http://" + host):
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path == "/":
            body = self.server.page
            kind = "text/html; charset=utf-8"
        elif path == "/api/snapshot":
            token = self.headers.get("X-AskMirror-Token", "")
            if not secrets.compare_digest(token, self.server.token):
                self.send_error(403)
                return
            try:
                body, revision = self.server.snapshot()
            except (OSError, ValueError, sqlite3.Error):
                self.send_error(503)
                return
            kind = "application/json; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.server.last_request = time.monotonic()
        unchanged = path == "/api/snapshot" and self.headers.get("X-AskMirror-Revision") == revision
        if unchanged:
            body = b""
        self.send_response(204 if unchanged else 200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)


def serve(folder, token, days, lang):
    from .cli import render_report

    page = render_report([], False, lang, days, live=True).encode()
    with LiveServer(folder, token, page) as server:
        print(server.server_port, flush=True)
        server.timeout = 1
        # Keep an open or sleeping tab usable. Retire abandoned servers after a day.
        while time.monotonic() - server.last_request < 86400:
            server.handle_request()


def launch(folder, days, lang):
    token = secrets.token_urlsafe(32)
    archive = Path(sys.argv[0]).absolute()
    cmd = (
        [sys.executable, str(archive)]
        if archive.suffix == ".pyz"
        else [sys.executable, "-m", "askmirror"]
    )
    flags = 0
    kwargs = {}
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    process = subprocess.Popen(
        cmd + ["_askmirror_live"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        **kwargs,
    )
    try:
        process.stdin.write(
            (
                json.dumps({"folder": str(folder), "token": token, "days": days, "lang": lang})
                + "\n"
            ).encode()
        )
        process.stdin.close()
        ready = queue.Queue()
        threading.Thread(target=lambda: ready.put(process.stdout.readline()), daemon=True).start()
        try:
            line = ready.get(timeout=30)
        except queue.Empty as exc:
            raise OSError("Unable to start the local report server.") from exc
        port = int(line.strip())
        if not 1 <= port <= 65535:
            raise ValueError("Invalid local report port.")
        return f"http://127.0.0.1:{port}/#{token}"
    except (ValueError, OSError):
        process.kill()
        process.wait()
        raise
    finally:
        process.stdout.close()
