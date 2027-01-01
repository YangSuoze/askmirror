"""CLI and the silent, non-blocking-on-error prompt hook."""

import json
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from . import __version__, records
from .classifier import LABELS, ZH, classify


def capture(source: str, stream, folder: Path):
    if source not in records.SOURCES:
        return
    event = json.load(stream)
    if not isinstance(event, dict) or event.get("hook_event_name") != "UserPromptSubmit":
        return
    text = event.get("prompt")
    if isinstance(text, str) and text.strip() and not event.get("agent_id"):
        records.record(folder, source, classify(text))


def example_rows(today):
    """Synthetic daily counts only, never inserted into the journal."""
    import random

    rng = random.Random(102)
    rows = []
    for offset in range(89, -1, -1):
        day = today - timedelta(days=offset)
        for source in records.SOURCES:
            n = rng.randint(2, 13 if source == "codex" else 10)
            counts = (
                rng.randrange(1, n),
                rng.randrange(0, n // 3 + 1),
                rng.randrange(1, n),
                rng.randrange(0, 2),
            )
            rows.extend(
                [day.isoformat(), source, label, count]
                for label, count in zip(LABELS, counts)
                if count
            )
    return rows


def render_report(rows, demo, lang):
    from importlib import resources

    data = {
        "today": date.today().isoformat(),
        "demo": demo,
        "lang": lang,
        "rows": rows,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    template = resources.files("askmirror").joinpath("report.html").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("__ASKMIRROR_DATA__", payload)


def report(args):
    from .integration import atomic_write

    rows = example_rows(date.today()) if args.demo else records.daily(records.home())
    path = records.home() / ("demo.html" if args.demo else "report.html")
    if args.output:
        path = Path(args.output).expanduser().absolute()
        if path.suffix.lower() != ".html" or path.exists() or path.is_symlink():
            raise ValueError("Use a new .html path / 请指定尚不存在的 .html 文件")
    atomic_write(path, render_report(rows, args.demo, args.lang).encode())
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
    pct = summary["teacher_pct"]
    if pct is None:
        print(
            "暂无可比较的记录。请用 askmirror status 检查配置，或用 askmirror report --demo 预览。"
        )
    else:
        print(
            f"老师 {summary['teacher']} 条 ({pct:.1f}%)   执行者 {summary['task']} 条 ({100 - pct:.1f}%)"
        )
        print("其他不计入占比。用 askmirror report 查看每日变化。")


def parser():
    import argparse

    def positive(value):
        n = int(value)
        if not 1 <= n <= 100000:
            raise argparse.ArgumentTypeError("expected 1–100000")
        return n

    cli = argparse.ArgumentParser(prog="askmirror", description="问镜 · Local prompt reflection")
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
    summary = sub.add_parser("stats", help="统计 / show counts")
    period = summary.add_mutually_exclusive_group()
    period.add_argument("--days", type=positive, default=7)
    period.add_argument("--all", dest="days", action="store_const", const=0)
    summary.add_argument("--source", choices=("all", *records.SOURCES), default="all")
    summary.add_argument("--json", action="store_true")
    view = sub.add_parser("report", help="离线复盘 / open offline report")
    view.add_argument("--demo", action="store_true", help="synthetic data only")
    view.add_argument("--no-open", action="store_true")
    view.add_argument("--output", metavar="NEW.html")
    view.add_argument("--lang", choices=("zh", "en"), default="zh")
    log = sub.add_parser("recent", help="最近记录 / show recent labels")
    log.add_argument("--limit", type=positive, default=10)
    label = sub.add_parser("label", help="修正分类 / correct a label")
    label.add_argument("id", type=int)
    label.add_argument("label", choices=LABELS)
    preview = sub.add_parser("classify", help="试分类 / preview without recording")
    preview.add_argument("text", nargs="?", help="omit to read from stdin")
    return cli


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["_askmirror_submit"]:
        # Never return prompt data, diagnostics or instructions to the host.
        # Bound the data folder to the installed archive, independent of cwd.
        try:
            capture(argv[1], sys.stdin.buffer, Path(sys.argv[0]).absolute().parent)
        except Exception:  # noqa: BLE001 - never let hook errors disturb the host
            return 0
        return 0

    args = parser().parse_args(argv or ["stats"])
    try:
        if args.command in ("install", "uninstall", "status"):
            from .integration import configure

            configure(args.command, args.target, getattr(args, "dry_run", False))
            if args.command == "status":
                print(f"数据目录 / data  {records.home()}")
                last = (
                    records.recent(records.home(), 1)
                    if (records.home() / "events.sqlite3").exists()
                    else []
                )
                print("最近一条 / latest ", last[0][1] if last else "—")
        elif args.command == "stats":
            stats(args)
        elif args.command == "recent":
            for num, ts, source, label, edited in records.recent(records.home(), args.limit):
                print(
                    f"#{num}  {ts}  {records.SOURCES[source]}  {ZH[label]} ({label}){' *' if edited else ''}"
                )
        elif args.command == "label":
            records.relabel(records.home(), args.id, args.label)
            print(f"#{args.id}  {ZH[args.label]} ({args.label})")
        elif args.command == "classify":
            label = classify(args.text if args.text is not None else sys.stdin.read())
            print(f"{label}  {ZH[label]}")
        elif args.command == "report":
            report(args)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"AskMirror: {exc}", file=sys.stderr)
        return 1
    return 0
