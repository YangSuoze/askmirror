"""Read at most one preceding turn. Never include tool traffic, instructions or reasoning."""

import json
import os
import stat
from pathlib import Path

MAX_TAIL = 256 * 1024


def _text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        part["text"]
        for part in content
        if isinstance(part, dict)
        and part.get("type") in ("text", "Text", "output_text")
        and isinstance(part.get("text"), str)
    )


def form_reply(text):
    """Desktop question cards are one reply. Strip IDs and separate the AI's question."""
    if not text.strip().startswith("<send_user_message_question_reply>"):
        return text, ""
    try:
        parts = json.loads(text.strip().split(">", 1)[1].rsplit("</", 1)[0])
        if not isinstance(parts, list):
            return "", ""
        answers = "\n".join(part["answer"] for part in parts)
        questions = "\n".join(part["question"] for part in parts)
        return answers, questions
    except (TypeError, ValueError, KeyError, IndexError, RecursionError):
        return "", ""


def message(source, row, session):
    if not isinstance(row, dict):
        return None
    if source == "codex":
        payload = row.get("payload")
        if not isinstance(payload, dict):
            return None
        if row.get("type") == "event_msg":
            if payload.get("type") == "item_completed":
                item = payload.get("item")
                if not isinstance(item, dict):
                    return None
                if item.get("type") == "UserMessage":
                    return ("user", _text(item.get("content")))
                if item.get("type") == "AgentMessage" and item.get("phase") != "commentary":
                    return ("assistant", _text(item.get("content")))
            if payload.get("type") == "user_message":
                return ("user", _text(payload.get("message")))
            if payload.get("type") == "agent_message" and payload.get("phase") != "commentary":
                return ("assistant", _text(payload.get("message")))
        if (
            row.get("type") == "response_item"
            and payload.get("type") == "message"
            and payload.get("role") == "assistant"
            and payload.get("phase") != "commentary"
        ):
            return ("assistant", _text(payload.get("content")))
    elif source == "claude":
        if (
            row.get("sessionId", session) != session
            or row.get("isSidechain")
            or row.get("isMeta")
            or row.get("isCompactSummary")
            or row.get("isVisibleInTranscriptOnly")
            or row.get("isSynthetic")
            or row.get("agentId")
            or "toolUseResult" in row
            or row.get("type") not in ("user", "assistant")
        ):
            return None
        message = row.get("message")
        if isinstance(message, dict) and message.get("role") == row["type"]:
            parts = message.get("content")
            if isinstance(parts, list) and any(
                isinstance(x, dict) and x.get("type") in ("tool_result", "tool_use") for x in parts
            ):
                return None
            return (row["type"], _text(parts))
    return None


def previous_turn(source, event):
    """Best effort. Transcript formats can change; unknown formats yield no context."""
    name = event.get("transcript_path")
    session = event.get("session_id")
    if (
        not isinstance(name, str)
        or not isinstance(session, str)
        or not session
        or len(session) > 128
    ):
        return {}
    if source == "codex":
        root = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    else:
        root = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    try:
        path = Path(name)
        if (
            not path.is_absolute()
            or path.suffix != ".jsonl"
            or path.is_symlink()
            or not (path.stem == session or path.stem.endswith("-" + session))
        ):
            return {}
        real = path.resolve(strict=True)
        real.relative_to(root.resolve(strict=True))
        info = real.stat()
        if not stat.S_ISREG(info.st_mode):
            return {}
        with real.open("rb") as stream:
            start = max(0, info.st_size - MAX_TAIL)
            stream.seek(start)
            lines = stream.read(MAX_TAIL).splitlines()
        if start:
            lines = lines[1:]
    except (ValueError, OSError, RuntimeError):
        return {}
    current = event["prompt"].strip()
    dialog = []
    for line in lines:
        try:
            item = message(source, json.loads(line), session)
        except (ValueError, RecursionError):
            continue
        if source == "codex" and item and item[0] == "user":
            if item[1].lstrip().startswith("<heartbeat>"):
                continue
            item = ("user", form_reply(item[1])[0])
        if item and item[1].strip():
            dialog.append((item[0], item[1].strip()))
    # Hosts can flush the current prompt before or just after starting the hook.
    # If it is already present, never pass its answer back as previous context.
    if dialog and dialog[-1] == ("user", current):
        dialog.pop()
    if not dialog or dialog[-1][0] != "assistant":
        return {}
    answer = dialog.pop()[1]
    result = {"assistant": answer[-850:]}
    for role, text in reversed(dialog):
        if role == "user":
            result["user"] = text[-400:]
            break
    return result
