# AskMirror

[中文说明](../README.md)

How often do you ask AI a question, correct an answer, or hand off a task? AskMirror counts text submissions in local Codex and Claude Code sessions. It runs offline and never saves your prompt text. English and Chinese rules are included.

## Install

Use [uv](https://docs.astral.sh/uv/) and Git to install the CLI.

```sh
uv tool install git+https://github.com/YangSuoze/askmirror.git
askmirror install
```

Choose `askmirror install codex` or `askmirror install claude` to configure only one client. Add `--dry-run` to preview changes. If your shell cannot find the executable, run `uv tool update-shell` and restart the terminal.

Alternatively, download [askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest) and replace `askmirror` with `python3 askmirror.pyz` in each command. On Windows, use `py -3 askmirror.pyz`. Requires Python 3.9 or newer with SQLite, no extra packages.

Restart the client. In Codex use `/hooks` in the CLI or **Settings → Hooks** on desktop to review and trust the `UserPromptSubmit` handler pointing to `askmirror.pyz`. In Claude Code start a fresh session in a trusted workspace. Send a question, then check `askmirror recent`. The status command checks configuration and cannot determine whether a client has granted trust.

## Review

```sh
askmirror report --demo --lang en
askmirror report --lang en
askmirror stats --days 30 --source codex --json
askmirror recent --limit 10
askmirror label 12 correction
askmirror status
```

The HTML snapshot includes daily totals by client for the entire local journal. Use its filters to explore 7, 30 or 90 days. Regenerate to see newer data. Demo mode uses only synthetic counts.

| Example | Label | Role |
| --- | --- | --- |
| Why is this slow? | `question` | Teacher |
| You missed an edge case. | `correction` | Teacher |
| Could you refactor this? | `task` | Executor |
| Thanks! | `other` | Excluded from the two shares |

One primary label per nonempty text submission. The teacher share is (questions + corrections) / (questions + corrections + tasks). Ambiguous prompts, short replies and messages combining multiple intentions can be misclassified. Change a label using its local number. Ratios describe behavior and do not measure learning.

## Privacy and limitations

The hook reads the host's JSON on stdin, classifies the first 32,768 characters and stays silent. It never reads transcripts or attachments, calls an API, or sends context back to the model. The client itself may retain logs. Each record in `~/.askmirror/events.sqlite3` contains an incrementing ID, local timestamp with offset, source, label and manual-edit flag. Review the daily activity patterns in a report before sharing.

The installer merges user-level `~/.codex/hooks.json` and `~/.claude/settings.json` and places a portable copy in `~/.askmirror/askmirror.pyz`. It respects `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and `ASKMIRROR_HOME`. Keep the Python interpreter used during installation. It rejects symlinked settings, malformed JSON and duplicate keys. No trust settings are modified.

Only submissions delivered by the local [Codex](https://developers.openai.com/codex/hooks/) and [Claude Code](https://code.claude.com/docs/en/hooks#userpromptsubmit) hooks are counted. Later failures, cancellations, automated submissions and resends can still count. No historical import. Missing hooks, managed policies and storage issues can cause gaps. Run the installer again after an upgrade. Use `askmirror uninstall` **before** removing the CLI with `uv tool uninstall askmirror`. This keeps local data. Delete the dedicated data directory and any exported snapshots separately if you no longer need them.

[MIT license](../LICENSE)
