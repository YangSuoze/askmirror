"""CLI and the silent, non-blocking-on-error prompt hook."""

import json
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from . import __version__, records
from .classifier import (
    LABELS,
    REASONS,
    ZH,
    Decision,
    check_model,
    classify,
)
from .context import form_reply, previous_turn
from .providers import PROVIDERS, ModelError, Settings


def capture(source: str, stream, folder: Path):
    if source not in records.SOURCES:
        return
    event = json.load(stream)
    if not isinstance(event, dict) or event.get("hook_event_name") != "UserPromptSubmit":
        return
    text = event.get("prompt")
    if isinstance(text, str) and text.strip() and not event.get("agent_id"):
        question = ""
        if source == "codex":
            if text.lstrip().startswith("<heartbeat>"):
                return
            text, question = form_reply(text)
            if not text.strip():
                return
        event_id = records.record(folder, source, session=event.get("session_id"))
        context = {}
        try:
            settings = Settings.load(folder, source)
            if settings.context:
                context = (
                    {"assistant": question[-850:]} if question else previous_turn(source, event)
                )
            result = classify(text, settings, context)
        except ModelError as exc:
            result = Decision("other", exc.code)
        except (ValueError, TypeError, OverflowError):
            result = Decision("other", "invalid")
        records.complete(folder, event_id, result, bool(context))


def example_rows(today):
    """Synthetic daily counts only, never inserted into the journal."""
    import random

    rng = random.Random(102)
    rows = []
    for offset in range(89, -1, -1):
        day = today - timedelta(days=offset)
        for source in records.SOURCES:
            n = rng.randint(2, 13 if source == "codex" else 10)
            compared = (
                rng.randrange(1, n),
                rng.randrange(0, n // 3 + 1),
                rng.randrange(1, n),
            )
            neutral = rng.randrange(0, 2)
            counts = (
                *compared,
                neutral if offset % 2 else 0,
                (neutral if offset % 2 == 0 else 0) + int(offset % 4 == 0 and source == "codex"),
            )
            rows.extend(
                [day.isoformat(), source, label, count]
                for label, count in zip(LABELS, counts)
                if count
            )
    return rows


def render_report(rows, demo, lang, days=7, messages=None, live=False):
    from base64 import b64encode
    from importlib import resources

    today = date.today()
    # A first import may contain only older conversations. Start on a populated
    # period while keeping the actual snapshot date and newer periods reachable.
    latest = max((date.fromisoformat(r[0]) for r in rows if r[2] != "legacy"), default=today)
    age = (today - latest).days
    data = {
        "today": today.isoformat(),
        "days": days,
        "offset": age if age >= days else 0,
        "demo": demo,
        "lang": lang,
        "rows": rows,
        "messages": messages or [],
        "live": live,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    package = resources.files("askmirror")
    template = package.joinpath("report.html").read_text(encoding="utf-8")
    # Keep exported reports portable. Neither fonts nor chart code require a network.
    for face in ("latin", "han"):
        font = package.joinpath(f"folio-{face}.woff2").read_bytes()
        template = template.replace(f"__FONT_{face.upper()}__", b64encode(font).decode("ascii"))
    licenses = package.joinpath("FONTS.txt").read_text(encoding="utf-8")
    template = template.replace("__FONT_LICENSES__", licenses)
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("__ASKMIRROR_DATA__", payload)


def report(args):
    from .integration import atomic_write

    if not (args.demo or args.no_open or args.output or getattr(args, "snapshot", False)):
        import webbrowser

        from .live import launch

        url = launch(records.home(), args.days, args.lang)
        print("实时报告已启动 / Live report started")
        if not webbrowser.open(url):
            print(url)
        return
    rows = example_rows(date.today()) if args.demo else records.daily(records.home())
    if args.demo:
        messages = []
    else:
        from .history import report_messages

        messages = report_messages(records.home())
    path = records.home() / ("demo.html" if args.demo else "report.html")
    if args.output:
        path = Path(args.output).expanduser().absolute()
        if path.suffix.lower() != ".html" or path.exists() or path.is_symlink():
            raise ValueError("Use a new .html path / 请指定尚不存在的 .html 文件")
    atomic_write(path, render_report(rows, args.demo, args.lang, args.days, messages).encode())
    print(path)
    if not args.no_open:
        import webbrowser

        webbrowser.open(path.as_uri())


def stats(args):
    rows = records.daily(records.home(), args.days, args.source)
    summary = records.summarize(rows)
    if args.json:
        print(json.dumps({"days": args.days, "source": args.source, **summary}))
        return
    period = f"近 {args.days} 天" if args.days else "全部时间"
    source = records.SOURCES.get(args.source, "全部来源")
    print(f"AskMirror  {period} · {source} · 共 {summary['total']} 条")
    print("   ".join(f"{ZH[key]} {summary[key]}" for key in LABELS))
    if summary["legacy_excluded"]:
        print(f"另有 {summary['legacy_excluded']} 条旧版自动分类未计入。")
    pct = summary["teacher_pct"]
    if pct is None:
        print("暂无可比较的记录。用 askmirror status 检查配置，或用 askmirror import --all 补录。")
    else:
        print(
            f"老师 {summary['teacher']} 条 ({pct:.1f}%)   执行者 {summary['task']} 条 ({100 - pct:.1f}%)"
        )
        print("进度确认和其他不计入占比。用 askmirror report 查看每日变化。")


def add_model_options(cmd):
    import argparse

    cmd.add_argument(
        "--provider",
        choices=PROVIDERS,
        help="API providers receive prompt text, one potentially billable call per message",
    )
    cmd.add_argument("--model", help="model ID or local Ollama tag")
    cmd.add_argument("--port", type=int, help="Ollama port on 127.0.0.1")
    cmd.add_argument("--base-url", help="openai-compatible API root, e.g. https://example.com/v1")
    cmd.add_argument(
        "--key-env", metavar="NAME", help="environment variable name holding the API key"
    )
    cmd.add_argument(
        "--response-format",
        choices=("json_object", "json_schema"),
        help="openai-compatible output format",
    )
    cmd.add_argument(
        "--context",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="include the previous turn (default on for Ollama, off for API)",
    )


def parser():
    import argparse

    def positive(value):
        n = int(value)
        if not 1 <= n <= 100000:
            raise argparse.ArgumentTypeError("expected 1–100000")
        return n

    def history_options(cmd):
        cmd.add_argument(
            "--limit", type=positive, help="import at most N new messages, newest first"
        )
        cmd.add_argument(
            "--allow-api",
            action="store_true",
            help="authorize sending history to the selected API and potential charges",
        )
        cmd.add_argument(
            "--price",
            nargs=2,
            type=float,
            metavar=("INPUT", "OUTPUT"),
            help="API USD per million tokens, for estimates only",
        )
        cmd.add_argument(
            "--no-open", action="store_true", help="write the report without launching a browser"
        )
        cmd.add_argument("--lang", choices=("zh", "en"), default="zh")
        add_model_options(cmd)

    cli = argparse.ArgumentParser(
        prog="askmirror", description="问镜 · Prompt reflection for Codex and Claude Code"
    )
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(dest="command")
    for cmd, help_text in [
        ("install", "安装 / configure user hooks"),
        ("uninstall", "移除钩子 / remove hooks, keep journal"),
        ("status", "检查配置 / inspect hook configuration"),
    ]:
        cfg = sub.add_parser(cmd, help=help_text)
        cfg.add_argument("target", choices=("both", *records.SOURCES), nargs="?", default="both")
        if cmd != "status":
            cfg.add_argument("--dry-run", action="store_true")
        if cmd == "install":
            cfg.add_argument(
                "--wait",
                action=argparse.BooleanOptionalAction,
                default=None,
                help="wait for classification before continuing (short-lived sessions)",
            )
            cfg.add_argument(
                "--history",
                choices=("7", "30", "90", "all", "skip"),
                help="import local history and open your report, or skip",
            )
            history_options(cfg)
    past = sub.add_parser(
        "import", help="补录本地历史并打开复盘页 / import and review local history"
    )
    past.add_argument("target", choices=("both", *records.SOURCES), nargs="?", default="both")
    period = past.add_mutually_exclusive_group()
    period.add_argument("--days", type=positive, default=7)
    period.add_argument("--all", dest="days", action="store_const", const=0)
    past.add_argument(
        "--dry-run",
        action="store_true",
        help="count and estimate locally, without writes or inference",
    )
    history_options(past)
    summary = sub.add_parser("stats", help="统计 / show counts")
    period = summary.add_mutually_exclusive_group()
    period.add_argument("--days", type=positive, default=7)
    period.add_argument("--all", dest="days", action="store_const", const=0)
    summary.add_argument("--source", choices=("all", *records.SOURCES), default="all")
    summary.add_argument("--json", action="store_true")
    view = sub.add_parser("report", help="实时复盘 / open live report")
    view.add_argument("--demo", action="store_true", help="synthetic data only")
    view.add_argument("--no-open", action="store_true")
    view.add_argument("--output", metavar="NEW.html")
    view.add_argument("--snapshot", action="store_true", help="open an offline snapshot")
    view.add_argument("--lang", choices=("zh", "en"), default="zh")
    view.add_argument("--days", type=int, choices=(7, 30, 90), default=7)
    log = sub.add_parser("recent", help="最近记录 / show recent labels")
    log.add_argument("--limit", type=positive, default=10)
    label = sub.add_parser("label", help="修正分类 / correct a label")
    label.add_argument("id", type=int)
    label.add_argument("label", choices=LABELS)
    preview = sub.add_parser("classify", help="试分类 / preview without recording")
    preview.add_argument("text", nargs="?", help="omit to read from stdin")
    preview.add_argument("--previous", help="previous assistant message for this preview")
    preview.add_argument(
        "--source", choices=tuple(records.SOURCES), help="use this client’s saved profile"
    )
    add_model_options(preview)
    return cli


def options(args, source=None):
    from dataclasses import replace

    overrides = {
        k: v
        for k, v in vars(args).items()
        if k in ("provider", "model", "port", "context", "base_url", "key_env", "response_format")
        and v is not None
    }
    if args.provider == "openai-compatible" and not (args.model and args.base_url):
        raise ValueError("openai-compatible requires --base-url and --model.")
    if args.base_url and args.provider != "openai-compatible":
        raise ValueError(
            "For a custom --base-url, specify --provider openai-compatible and --model."
        )
    if args.provider:
        # Reset credentials and context defaults when choosing a provider explicitly.
        return Settings(**overrides)
    return replace(Settings.load(records.home(), source), **overrides)


def describe(source, settings):
    endpoint = settings.base_url or f"127.0.0.1:{settings.port}"
    print(
        f"{records.SOURCES[source]}  {settings.provider}  {endpoint}  {settings.model}  context={settings.context}"
    )
    if settings.key_env:
        print(
            f"API key env  {settings.key_env}  ·  每条消息最多 1 次推理请求，可能计费 / up to one billable request per message"
        )
        if settings.context:
            print("发送当前消息及上一轮对话 / sends prompt and previous turn")
        else:
            print("仅发送当前消息 / sends current prompt only")


def status(configured):
    print(f"数据目录 / data  {records.home()}")
    last = records.recent(records.home(), 1) if (records.home() / "events.sqlite3").exists() else []
    print("最近一条 / latest ", last[0][1] if last else "—")
    failed = False
    for source in configured:
        try:
            profile = Settings.load(records.home(), source)
            describe(source, profile)
            check_model(profile)
            if profile.key_env:
                print("当前环境已设置密钥，未联网验证 / key present here, not verified online")
            else:
                print("本机模型可用 / local model present")
        except ModelError as exc:
            print(f"{records.SOURCES[source]}  {exc}", file=sys.stderr)
            failed = True
    return int(failed)


def choose_history(args, targets):
    if args.history is not None:
        return args.history
    folder = records.home()
    if (
        args.dry_run
        or not sys.stdin.isatty()
        or all((folder / f"model-{source}.json").exists() for source in targets)
    ):
        return "skip"
    while True:
        try:
            value = (
                input(
                    "导入本地历史并查看复盘？ / Import local history? 7 / 30 / 90 / all / skip [7] "
                )
                .strip()
                .lower()
                or "7"
            )
        except EOFError:
            return "skip"
        if value in ("7", "30", "90", "all", "skip"):
            return value
        print("请输入 / Choose 7, 30, 90, all or skip.")


def backfill(args, profiles, days):
    from argparse import Namespace

    from . import history

    if history.run(records.home(), profiles, days, args):
        stats(
            Namespace(days=days, source=args.target if args.target != "both" else "all", json=False)
        )
        window = next((d for d in (7, 30, 90) if days and d >= days), 90)
        report(
            Namespace(demo=False, days=window, output=None, no_open=args.no_open, lang=args.lang)
        )


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["_askmirror_live"]:
        from .live import serve

        config = json.loads(sys.stdin.readline())
        serve(Path(config["folder"]), config["token"], config["days"], config["lang"])
        return 0
    if argv[:1] == ["_askmirror_submit"]:
        # Never return prompt data, diagnostics or instructions to the host.
        # Bound the data folder to the installed archive, independent of cwd.
        try:
            capture(argv[1], sys.stdin.buffer, Path(sys.argv[0]).absolute().parent)
        except Exception:  # noqa: BLE001 - never let hook errors disturb the host
            return 0
        return 0

    args = parser().parse_args(argv or ["stats"])
    settings = None
    try:
        if args.command in ("install", "uninstall", "status"):
            from .integration import configure

            profiles = {}
            if args.command == "install":
                targets = records.SOURCES if args.target == "both" else [args.target]
                period = choose_history(args, targets)
                for source in targets:
                    settings = options(args, source)
                    describe(source, settings)
                    if not args.dry_run:
                        check_model(settings)
                    profiles[source] = settings
            configured = configure(
                args.command,
                args.target,
                getattr(args, "dry_run", False),
                profiles,
                wait=getattr(args, "wait", None),
            )
            if args.command == "status":
                return status(configured)
            if args.command == "install" and period != "skip":
                backfill(args, profiles, 0 if period == "all" else int(period))
        elif args.command == "import":
            targets = records.SOURCES if args.target == "both" else [args.target]
            backfill(args, {source: options(args, source) for source in targets}, args.days)
        elif args.command == "stats":
            stats(args)
        elif args.command == "recent":
            for num, ts, source, label, method, contextual in records.recent(
                records.home(), args.limit
            ):
                suffix = " · 上下文 / context" if contextual else ""
                print(
                    f"#{num}  {ts}  {records.SOURCES[source]}  {ZH[label]} ({label})  {REASONS[method]}{suffix}"
                )
        elif args.command == "label":
            records.relabel(records.home(), args.id, args.label)
            print(f"#{args.id}  {ZH[args.label]} ({args.label})")
        elif args.command == "classify":
            settings = options(args, args.source)
            if args.previous and not settings.context:
                raise ValueError("To include --previous, explicitly enable --context.")
            previous = {"assistant": args.previous} if args.previous else None
            result = classify(
                args.text if args.text is not None else sys.stdin.read(), settings, previous
            )
            print(f"{result.label}  {ZH[result.label]}  {REASONS[result.reason]}")
        elif args.command == "report":
            report(args)
    except KeyboardInterrupt:
        return 130
    except ModelError as exc:
        print(f"AskMirror: {exc}", file=sys.stderr)
        if exc.code == "no_key" and settings:
            print(f"Set {settings.key_env} in the client environment.", file=sys.stderr)
        if settings and settings.provider == "ollama" and exc.code in ("unavailable", "missing"):
            print(
                "请启动本机 Ollama / Start Ollama (https://ollama.com/download)\n"
                f"  ollama pull {settings.model}",
                file=sys.stderr,
            )
        return 1
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"AskMirror: {exc}", file=sys.stderr)
        return 1
    return 0
