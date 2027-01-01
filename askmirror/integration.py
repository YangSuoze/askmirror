"""Install a self-contained hook with absolute paths and merge user JSON safely."""

import io
import json
import os
import shlex
import sys
import tempfile
import zipfile
from importlib import resources
from pathlib import Path

from .records import SOURCES, home

EVENT = "UserPromptSubmit"
RUNTIME = "askmirror.pyz"
FILES = (
    "__init__.py",
    "__main__.py",
    "classifier.py",
    "cli.py",
    "context.py",
    "history.py",
    "live.py",
    "integration.py",
    "providers.py",
    "records.py",
    "report.html",
    "folio-latin.woff2",
    "folio-han.woff2",
    "FONTS.txt",
)


def build_archive() -> bytes:
    """Also works when run from the distribution .pyz or a wheel."""
    root = resources.files("askmirror")
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as out:
        entry = "from askmirror.cli import main\nraise SystemExit(main())\n"
        out.writestr(zipfile.ZipInfo("__main__.py"), entry, zipfile.ZIP_DEFLATED)
        for name in FILES:
            info = zipfile.ZipInfo("askmirror/" + name)
            out.writestr(info, root.joinpath(name).read_bytes(), zipfile.ZIP_DEFLATED)
    return data.getvalue()


def atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def config_path(source: str) -> Path:
    env, filename = {
        "codex": ("CODEX_HOME", "hooks.json"),
        "claude": ("CLAUDE_CONFIG_DIR", "settings.json"),
    }[source]
    return (
        Path(os.environ.get(env) or Path.home() / ("." + source)).expanduser().absolute() / filename
    )


def handler(source, *, wait=False):
    runtime = home() / RUNTIME
    exe = Path(sys.executable).absolute()
    if os.name == "nt":
        # Forward slashes work with Python and Git Bash. Codex on Windows
        # may run the hook under PowerShell, which needs the call operator.
        if any(c in str(runtime) + str(exe) for c in "$`%!\n\r"):
            raise ValueError("Choose a Windows install path without shell metacharacters.")
        command = f'"{exe.as_posix()}" -I "{runtime.as_posix()}" _askmirror_submit {source}'
    else:
        command = shlex.join([str(exe), "-I", str(runtime), "_askmirror_submit", source])
    result = {"type": "command", "command": command, "timeout": 145}
    if not wait:
        result["async"] = True
    if os.name == "nt" and source == "codex":
        # A simple absolute executable name is valid in both cmd and PowerShell.
        if all(c.isalnum() or c in "_.:/-" for c in exe.as_posix()):
            result["commandWindows"] = command.replace(f'"{exe.as_posix()}"', exe.as_posix(), 1)
        else:
            result["commandWindows"] = "& " + command
    return result


def _pairs(items):
    result = {}
    for key, val in items:
        if key in result:
            raise ValueError("Cannot edit JSON with duplicate keys.")
        result[key] = val
    return result


def _read(path: Path):
    if path.is_symlink():
        raise ValueError(f"Refusing to edit a symlink: {path}")
    before = path.read_bytes() if path.exists() else None
    doc = {} if before is None else json.loads(before.decode("utf-8-sig"), object_pairs_hook=_pairs)
    if not isinstance(doc, dict) or not isinstance(doc.get("hooks", {}), dict):
        raise ValueError(f"Expected a JSON object and hooks object in {path}")  # noqa: TRY004
    groups = doc.get("hooks", {}).get(EVENT, [])
    if not isinstance(groups, list) or not all(
        isinstance(g, dict)
        and isinstance(g.get("hooks"), list)
        and all(isinstance(h, dict) for h in g["hooks"])
        for g in groups
    ):
        raise ValueError(f"Unexpected {EVENT} structure in {path}")
    return before, doc, groups


def _ours(h, source):
    cmd = h.get("command")
    if h.get("type") != "command" or not isinstance(cmd, str):
        return False
    try:
        parts = shlex.split(cmd)
    except ValueError:
        return False
    return (
        len(parts) == 5
        and parts[1] == "-I"
        and Path(parts[2]).name == RUNTIME
        and parts[3:] == ["_askmirror_submit", source]
    )


def _change(doc, groups, source, replacement):
    before = json.dumps(doc)
    found = False
    updated = []
    for group in groups:
        remaining = []
        removed = False
        for h in group["hooks"]:
            if _ours(h, source):
                removed = True
                if replacement is not None and not found:
                    remaining.append(replacement)
                found = True
            else:
                remaining.append(h)
        if remaining or not removed:
            updated.append({**group, "hooks": remaining})
    if replacement is not None and not found:
        updated.append({"hooks": [replacement]})
    if replacement is None and not found:
        return None
    if updated:
        doc.setdefault("hooks", {})[EVENT] = updated
    else:
        del doc["hooks"][EVENT]
        if not doc["hooks"]:
            del doc["hooks"]
    if json.dumps(doc) != before:
        return (json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    return None


def configure(action: str, target: str, dry_run=False, settings=None, *, wait=None):
    install = action == "install"
    sources = list(SOURCES) if target == "both" else [target]
    changes = []
    configured = []
    for source in sources:
        path = config_path(source)
        before, doc, groups = _read(path)
        matches = [h for g in groups for h in g["hooks"] if _ours(h, source)]
        # Preserve a client's chosen timing across upgrades or provider changes.
        current_wait = bool(matches) and not matches[0].get("async", False)
        should_wait = current_wait if wait is None else wait
        mode = "同步 / wait" if should_wait else "异步 / async"
        if action == "status":
            state = "未配置 / absent"
            if matches:
                configured.append(source)
                state = f"已配置 / configured  {mode}"
                if not (home() / RUNTIME).is_file() or matches != [
                    handler(source, wait=current_wait)
                ]:
                    state = "请重新安装或核对路径 / check paths"
            print(f"{SOURCES[source]}  {state}  {path}")
        else:
            replacement = handler(source, wait=should_wait) if install else None
            changes.append((path, before, _change(doc, groups, source, replacement)))
            if install:
                print(f"{SOURCES[source]}  {mode}")
                if dry_run:
                    print(replacement["command"])
        if doc.get("disableAllHooks") or doc.get("allowManagedHooksOnly"):
            print(f"{path}  用户钩子可能被禁用 / user hooks may be disabled")
    if action == "status":
        return configured
    if not dry_run and install:
        runtime = home() / RUNTIME
        content = build_archive()
        if runtime.is_symlink() or not runtime.is_file() or runtime.read_bytes() != content:
            atomic_write(runtime, content)
        if settings is not None:
            for source in sources:
                profile = settings[source] if isinstance(settings, dict) else settings
                atomic_write(home() / f"model-{source}.json", profile.dump())
    for path, before, after in changes:
        if after is None:
            print(f"无需改动 / unchanged  {path}")
            continue
        if not dry_run:
            if path.is_symlink() or (path.read_bytes() if path.exists() else None) != before:
                raise ValueError(f"Settings changed during installation. Retry: {path}")
            atomic_write(path, after)
        print(f"{'[dry-run] ' if dry_run else ''}{action}  {path}")
    if not dry_run:
        if install:
            print("重启客户端 / Restart the client.")
            if "codex" in sources:
                print(
                    "Codex → /hooks 或 Settings → Hooks 中审核并信任 AskMirror / review and trust."
                )
        else:
            print("已保留本地数据 / Local data retained.")
