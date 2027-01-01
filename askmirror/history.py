"""Explicit, local history import. Never cache transcript text on disk."""

import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from . import records
from .classifier import ADJUDICATE, INTENT, OUTCOME, classify, model_inputs
from .context import message
from .integration import config_path
from .providers import ModelError

MAX_LINE = 8 * 1024 * 1024
# Local price snapshots for the two bundled API profiles. USD per million tokens.
RATES = {
    ("openai", "gpt-4.1-mini"): (0.4, 1.6),
    ("anthropic", "claude-haiku-4-5-20251001"): (1, 5),
}


@dataclass
class Prompt:
    source: str
    at: datetime
    token: bytes
    session: str = field(repr=False)
    text: str = field(repr=False)
    previous: dict = field(repr=False)


@dataclass
class Plan:
    pending: list = field(default_factory=list)
    matches: list = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)
    files: Counter = field(default_factory=Counter)
    invalid: int = 0
    unreadable: int = 0


def timestamp(value):
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("missing timestamp")
    # Python 3.9 accepts three or six fractional digits and needs an explicit UTC offset.
    value = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), value, count=1)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("missing UTC offset")
    return dt.astimezone()


def paths(source, plan):
    home = config_path(source).parent
    roots = ("sessions", "archived_sessions") if source == "codex" else ("projects",)

    def error(_):
        plan.unreadable += 1

    for name in roots:
        root = home / name
        if root.is_symlink() or not root.is_dir():
            continue
        for folder, dirs, files in os.walk(root, onerror=error):
            base = Path(folder)
            dirs[:] = sorted(
                d
                for d in dirs
                if d != "subagents"
                and not (base / d).is_symlink()
                and (source == "codex" or base == root)
            )
            for filename in sorted(files):
                path = base / filename
                if (
                    path.suffix == ".jsonl"
                    and not filename.startswith(("agent-", "."))
                    and ".orphaned-" not in filename
                    and not path.is_symlink()
                    and path.is_file()
                ):
                    yield path


def rows(stream, plan):
    while True:
        line = stream.readline(MAX_LINE + 1)
        if not line:
            return
        if len(line) > MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = stream.readline(MAX_LINE + 1)
            plan.invalid += 1
            continue
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if isinstance(row, dict):
                yield row
            else:
                plan.invalid += 1
        except (ValueError, RecursionError):
            plan.invalid += 1


# Claude can wrap client-generated events in user envelopes. These are protocol
# markers, not intent rules. Never send command output or notifications to a model.
WRAPPERS = (
    "<local-command-",
    "<command-name>",
    "<command-message>",
    "<task-notification>",
    "<system-reminder>",
    "<teammate-message",
    "<bash-stdout>",
    "<bash-stderr>",
    "<feedback>",
    "<turn_aborted>",
    "<environment_context>",
    "<subagent_notification>",
)


def transcript(source, path, stream, plan, start, now, context):
    session = path.stem
    if source == "codex":
        # Archived files keep the same stem. Metadata, when present, is authoritative.
        session = re.sub(r"^rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-", "", session)
    user = answer = ""
    fork_start = None
    occurrences = Counter()
    for row in rows(stream, plan):
        if source == "codex" and row.get("type") == "session_meta":
            info = row.get("payload")
            if not isinstance(info, dict):
                return
            origin = info.get("source")
            if (
                (isinstance(origin, dict) and "subagent" in origin)
                or origin == "subagent"
                or info.get("agent_role")
            ):
                return
            if isinstance(info.get("id"), str):
                session = info["id"]
            if info.get("forked_from_id"):
                try:
                    fork_start = timestamp(info.get("timestamp") or row.get("timestamp"))
                except (ValueError, OverflowError, OSError):
                    plan.invalid += 1
                    return
            continue
        if row.get("agent_id") or row.get("isSidechain") or row.get("isMeta"):
            continue
        item = message(source, row, session)
        if not item:
            continue
        role, text = item
        if not text.strip():
            continue
        try:
            text.encode("utf-8")
        except UnicodeError:
            plan.invalid += 1
            continue
        if role == "assistant":
            if context:
                answer = text.strip()[-850:]
            continue
        if text.lstrip().startswith(WRAPPERS):
            continue
        previous = {}
        if context and answer:
            previous["assistant"] = answer
            if user:
                previous["user"] = user
        user, answer = text.strip()[-400:] if context else "", ""
        try:
            at = timestamp(row.get("timestamp"))
        except (ValueError, OverflowError, OSError):
            plan.invalid += 1
            continue
        if at > now or (start and at.date() < start) or (fork_start and at < fork_start):
            continue
        # Claude UUIDs survive forks. Codex may repeat identical text in one session,
        # even at one timestamp. Distinguish occurrences without hashing the prompt.
        uid = row.get("uuid") if source == "claude" else None
        if isinstance(uid, str) and uid:
            identity = [source, uid]
        else:
            instant = at.timestamp()
            occurrences[instant] += 1
            identity = [source, session, instant, occurrences[instant]]
        token = hashlib.sha256(json.dumps(identity).encode()).digest()
        # One character beyond the classifier limit is enough to trigger the
        # too-long review path. Truncated prompts are never classified.
        yield Prompt(source, at, token, session, text[:6601], previous)


def scan(folder, profiles, days, limit=None):
    now = datetime.now().astimezone()
    start = now.date() - timedelta(days=days - 1) if days else None
    plan = Plan()
    seen, live = records.history_index(folder)
    for source, settings in profiles.items():
        for path in paths(source, plan):
            try:
                with path.open("rb") as stream:
                    plan.files[source] += 1
                    for prompt in transcript(
                        source, path, stream, plan, start, now, settings.context
                    ):
                        if prompt.token in seen:
                            plan.skipped[source] += 1
                        else:
                            seen.add(prompt.token)
                            plan.pending.append(prompt)
            except OSError:
                plan.unreadable += 1

    # Prefer the closest timestamps across the whole batch. Hooks and transcripts
    # can be flushed in either order. Before 0.5 there was no session hint.
    slots = defaultdict(list)
    for num, source, when, hint in live:
        try:
            slots[source, int(timestamp(when).timestamp())].append((num, hint))
        except (ValueError, OSError, OverflowError):
            continue
    pending = sorted(plan.pending, key=lambda p: p.at.timestamp(), reverse=True)
    if slots:
        for delta in sorted(range(-10, 11), key=abs):
            remaining = []
            for p in pending:
                available = slots.get((p.source, int(p.at.timestamp()) + delta), [])
                for i, (num, hint) in enumerate(available):
                    if hint is None or hint == records.session_hint(p.session, num):
                        available.pop(i)
                        plan.matches.append((p.token, num))
                        plan.skipped[p.source] += 1
                        break
                else:
                    remaining.append(p)
            pending = remaining
    plan.pending = pending[:limit]
    return plan


def estimate(plan, profiles, price=None):
    """Print the local plan before contacting any inference service."""
    if price and not all(math.isfinite(p) and 0 <= p <= 1_000_000 for p in price):
        raise ValueError("Use non-negative USD prices per million tokens.")
    remote = False
    for source, settings in profiles.items():
        items = [p for p in plan.pending if p.source == source]
        print(
            f"{records.SOURCES[source]} · 会话文件 / files {plan.files[source]} · "
            f"已跳过重复 / duplicates {plan.skipped[source]} · 待导入 / new {len(items)}"
        )
        if not items:
            continue
        calls = first = extra = 0
        for p in items:
            inputs = model_inputs(p.text, settings, p.previous)
            if inputs:
                calls += 1
                payload, goal = inputs
                first += len((INTENT + payload + OUTCOME + goal).encode())
                extra += len((ADJUDICATE + payload).encode())
        if len(items) > calls:
            print(f"  超长，直接待复核 / too long for inference {len(items) - calls}")
        if not calls:
            continue
        print(
            f"  {settings.provider} · {settings.model} · 推理请求 / requests {2 * calls}–{3 * calls}"
        )
        if settings.provider == "ollama":
            continue
        remote = True
        print(f"  {settings.base_url} · 上一轮片段 / previous turn = {settings.context}")
        rates = price or RATES.get((settings.provider, settings.model))
        # Approximate 3 UTF-8 bytes/token, 100 schema/framing tokens and 48 output
        # tokens per request. The two scenarios differ in tie-breaker count only.
        inputs = (math.ceil(first / 3) + 200 * calls, math.ceil((first + extra) / 3) + 300 * calls)
        outputs = (96 * calls, 144 * calls)
        print(
            f"  估算 tokens / estimated · input {inputs[0]}–{inputs[1]} · output {outputs[0]}–{outputs[1]}"
        )
        if rates:
            low, high = [(i * rates[0] + o * rates[1]) / 1e6 for i, o in zip(inputs, outputs)]
            print(f"  粗估 / estimate USD {low:.5f}–{high:.5f} · 非上限 / not a cap")
        else:
            print("  未知单价 / for a USD estimate add --price INPUT OUTPUT (per 1M tokens)")
    if plan.invalid or plan.unreadable:
        print(f"跳过异常行 / invalid rows {plan.invalid} · 无法读取 / unreadable {plan.unreadable}")
    return remote


@contextmanager
def import_lock(folder):
    """One importer per journal. Never hold a SQLite transaction during model calls."""
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / "import.lock"
    if path.is_symlink():
        raise ValueError("Refusing to use a symlink as the import lock.")
    with path.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt

                if handle.tell() == 0:
                    handle.write(b"0")
                    handle.flush()
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("已有导入正在进行 / Another import is running.") from exc
        yield


def run(folder, profiles, days, args):
    """Return True when the caller should open a report, False for previews/cancel."""
    print("正在检查本机会话 / Scanning local sessions…", flush=True)
    with nullcontext() if args.dry_run else import_lock(folder):
        plan = scan(folder, profiles, days, args.limit)
        remote = estimate(plan, profiles, args.price)
        if args.dry_run:
            print("预览完毕，未调用模型、未写入 / Preview only. No inference or writes.")
            return False
        if remote:
            print(
                "历史消息原文将发到上述 API，可能计费 / Historical text will be sent to the API and may incur charges."
            )
            if not args.allow_api:
                if not sys.stdin.isatty():
                    raise ValueError(
                        "请先预览，再用 --allow-api 确认 / Preview first, then confirm with --allow-api."
                    )
                try:
                    answer = input("确认发送并导入？ / Send and import? [y/N] ")
                except EOFError:
                    answer = ""
                if answer.strip().lower() not in ("y", "yes", "是"):
                    print("已取消导入 / Import cancelled.")
                    return False
        if plan.matches or plan.pending:
            records.link_history(folder, plan.matches)
        total = len(plan.pending)
        done = 0
        try:
            for prompt in plan.pending:
                if done == 0 or done % 10 == 0:
                    print(f"导入中 / Importing {done}/{total}", flush=True)
                decision = classify(prompt.text, profiles[prompt.source], prompt.previous)
                done += records.save_history(
                    folder,
                    prompt.token,
                    prompt.at.isoformat(),
                    prompt.source,
                    decision,
                    bool(prompt.previous),
                )
        except (KeyboardInterrupt, ModelError):
            print(
                f"已保存 / Saved {done}/{total} · 重新运行可继续 / Run again to resume.",
                file=sys.stderr,
            )
            raise
        print(f"本次新增 / Imported {done}")
        if not done and not plan.matches and not any(plan.skipped.values()):
            print(
                "范围内未找到历史消息 / No history found. Try a wider period or check your session folders."
            )
        return True
