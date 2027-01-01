"""Provider configuration and stateless HTTP adapters. Never persist credentials."""

from __future__ import annotations

import json
import os
import re
import socket
from dataclasses import asdict, dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_MODEL = "qwen3:4b-instruct"
PROVIDERS = ("ollama", "openai", "anthropic", "openai-compatible")
# Official credentials are never implicitly forwarded to a configurable host.
DEFAULTS = {
    "ollama": (DEFAULT_MODEL, None, None),
    "openai": ("gpt-4.1-mini", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    "anthropic": ("claude-haiku-4-5-20251001", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY"),
    "openai-compatible": (None, None, "ASKMIRROR_API_KEY"),
}
ERRORS = {
    "unavailable": "模型服务不可用 / service unavailable",
    "missing": "找不到模型或接口 / model or endpoint missing",
    "invalid": "模型返回异常 / invalid response",
    "unsafe": "仅接受本机 Ollama 模型或安全的 API 地址 / unsafe endpoint or model",
    "config": "模型设置有误 / invalid configuration",
    "no_key": "未设置指定的 API 密钥环境变量 / missing API key environment variable",
    "auth": "API 认证失败或无权访问 / API authorization failed",
    "limited": "API 限流或配额不足 / rate limit or quota",
    "rejected": "API 拒绝请求，请检查模型和输出格式 / API request rejected",
    "timeout": "模型请求超时 / request timeout",
}


class ModelError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(ERRORS[code])


def _base_url(url):
    if (
        not isinstance(url, str)
        or not url.isascii()
        or any(c.isspace() or ord(c) < 32 or c in "\\?#@" for c in url)
    ):
        raise ModelError("unsafe")
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ModelError("unsafe") from exc
    if (
        not parsed.hostname
        or port == 0
        or not re.fullmatch(r"[A-Za-z0-9._:\-]+", parsed.hostname)
        or not re.fullmatch(r"[/A-Za-z0-9._~\-]*", parsed.path)
        or ".." in parsed.path.split("/")
        or parsed.path.rstrip("/").endswith("/chat/completions")
    ):
        raise ModelError("config")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "::1", "localhost")
    ):
        raise ModelError("unsafe")
    return url.rstrip("/")


@dataclass(frozen=True)
class Settings:
    model: str | None = None
    port: int = 11434
    context: bool | None = None
    provider: str = "ollama"
    base_url: str | None = None
    key_env: str | None = None
    response_format: str | None = None

    def __post_init__(self):
        if self.provider not in PROVIDERS:
            raise ModelError("config")
        model, url, key = DEFAULTS[self.provider]
        local = self.provider == "ollama"
        if self.model is None:
            object.__setattr__(self, "model", model)
        if self.context is None:
            object.__setattr__(self, "context", local)
        if (
            not isinstance(self.model, str)
            or not self.model
            or len(self.model) > 160
            or any(not (c.isalnum() or c in "-_./:") for c in self.model)
            or ".." in self.model
            or type(self.context) is not bool
            or type(self.port) is not int
            or not 1 <= self.port <= 65535
        ):
            raise ModelError("config")
        if local:
            if "cloud" in self.model.lower():
                raise ModelError("unsafe")
            if any(x is not None for x in (self.base_url, self.key_env, self.response_format)):
                raise ModelError("config")
            return
        if self.port != 11434:
            raise ModelError("config")
        if self.provider == "openai-compatible":
            url = _base_url(self.base_url)
            output = self.response_format or "json_object"
            if output not in ("json_object", "json_schema"):
                raise ModelError("config")
            object.__setattr__(self, "response_format", output)
        elif self.base_url not in (None, url) or self.response_format is not None:
            raise ModelError("config")
        key = key if self.key_env is None else self.key_env
        if not isinstance(key, str) or not re.fullmatch("[a-zA-Z_][a-zA-Z_0-9]{0,127}", key):
            raise ModelError("config")
        object.__setattr__(self, "base_url", url)
        object.__setattr__(self, "key_env", key)

    @classmethod
    def load(cls, folder: Path, source=None):
        path = folder / f"model-{source}.json" if source else None
        legacy = path is None or not path.exists()
        if legacy:
            path = folder / "model.json"
        if not path.exists():
            return cls()
        try:
            settings = cls(**json.loads(path.read_text(encoding="utf-8")))
            # Old shared files could only configure Ollama. Never opt both clients
            # into a network service based on one shared file.
            if legacy and settings.provider != "ollama":
                raise ModelError("config")
            return settings
        except (TypeError, ValueError, OSError) as exc:
            raise ModelError("config") from exc

    def dump(self):
        return (json.dumps(asdict(self), indent=2) + "\n").encode()

    def api_key(self):
        value = os.environ.get(self.key_env or "", "").strip()
        if not value or not value.isascii() or not value.isprintable() or " " in value:
            raise ModelError("no_key")
        return value


def _request(settings, route, body):
    """One direct POST. Never forward keys on redirects, retry a billable call or log bodies."""
    parsed = urlsplit(settings.base_url)
    key = settings.api_key()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if settings.provider == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    else:
        headers["Authorization"] = "Bearer " + key
    cls = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
    client = cls(parsed.hostname, parsed.port, timeout=40)
    try:
        client.request(
            "POST", parsed.path + route, json.dumps(body, ensure_ascii=False).encode(), headers
        )
        response = client.getresponse()
        if response.status != 200:
            codes = {
                401: "auth",
                403: "auth",
                404: "missing",
                408: "timeout",
                429: "limited",
                504: "timeout",
            }
            raise ModelError(
                codes.get(response.status, "unavailable" if response.status >= 500 else "rejected")
            )
        raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ModelError("invalid")
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("error") is not None:
            raise ModelError("invalid")
        return result
    except (TimeoutError, socket.timeout) as exc:
        raise ModelError("timeout") from exc
    except (OSError, HTTPException) as exc:
        raise ModelError("unavailable") from exc
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ModelError("invalid") from exc
    finally:
        client.close()


def api_content(settings, instruction, payload, schema):
    """Return one complete JSON string. Validation of its fields is shared with Ollama."""
    user = {"role": "user", "content": payload}
    spec = {"name": "askmirror_intent", "strict": True, "schema": schema}
    base = {"model": settings.model}
    try:
        if settings.provider == "openai":
            body = _request(
                settings,
                "/responses",
                {
                    **base,
                    "instructions": instruction,
                    "input": [user],
                    "store": False,
                    "max_output_tokens": 1024,
                    "text": {"format": {"type": "json_schema", **spec}},
                },
            )
            if body.get("status") != "completed":
                raise ModelError("invalid")
            messages = [m for m in body["output"] if m["type"] == "message"]
            if len(messages) != 1:
                raise ModelError("invalid")
            blocks = messages[0]["content"]
            kind = "output_text"
        elif settings.provider == "anthropic":
            body = _request(
                settings,
                "/messages",
                {
                    **base,
                    "system": instruction,
                    "messages": [user],
                    "max_tokens": 1024,
                    "output_config": {"format": {"type": "json_schema", "schema": schema}},
                },
            )
            if body.get("stop_reason") != "end_turn":
                raise ModelError("invalid")
            blocks = [
                b for b in body["content"] if b["type"] not in ("thinking", "redacted_thinking")
            ]
            kind = "text"
        elif settings.provider == "openai-compatible":
            output = {"type": settings.response_format}
            if settings.response_format == "json_schema":
                output["json_schema"] = spec
            else:
                instruction += "\nReturn only a JSON object matching this schema:\n" + json.dumps(
                    schema, ensure_ascii=False
                )
            body = _request(
                settings,
                "/chat/completions",
                {
                    **base,
                    "messages": [{"role": "system", "content": instruction}, user],
                    "response_format": output,
                    "max_tokens": 1024,
                    "stream": False,
                },
            )
            choices = body["choices"]
            if (
                len(choices) != 1
                or choices[0]["finish_reason"] != "stop"
                or choices[0]["message"].get("refusal")
            ):
                raise ModelError("invalid")
            return choices[0]["message"]["content"]
        else:
            raise ModelError("config")
        if len(blocks) != 1 or blocks[0]["type"] != kind:
            raise ModelError("invalid")
        return blocks[0]["text"]
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ModelError("invalid") from exc
