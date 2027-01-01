# AskMirror handbook

[Back to overview](README.en.md) · [中文手册](guide.md) · [Benchmarks](../benchmarks/README.md)

[Installation](#install) · [Choosing a classifier](#choose-a-classifier) · [Hook setup](#activate-the-hooks) · [Review](#review) · [Privacy](#privacy-and-limitations)

## Install

Install the CLI from the release wheel with [uv](https://docs.astral.sh/uv/). The demo requires no model or credentials.

```sh
uv tool install https://github.com/YangSuoze/askmirror/releases/download/v0.4.0/askmirror-0.4.0-py3-none-any.whl
askmirror report --demo --lang en
```

With Git installed, you can also install from source using `uv tool install git+https://github.com/YangSuoze/askmirror.git`.

If your shell cannot find the executable, run `uv tool update-shell` and restart the terminal. Alternatively, download [askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz) and replace `askmirror` with `python3 askmirror.pyz` in each command. On Windows, use `py -3 askmirror.pyz`. Requires Python 3.9 or newer with SQLite and no extra Python packages.

### Choose a classifier

The target (`codex`, `claude` or `both`) selects the client submitting messages. The provider selects the classification service. Add `--dry-run` to preview the configuration without writing files.

**API mode** requires an API key in the environment of both the installer and the client. Choose a command below. No Ollama installation is required.

```sh
# OPENAI_API_KEY
askmirror install codex --provider openai

# ANTHROPIC_API_KEY
askmirror install claude --provider anthropic

# Replace the placeholder API root and model ID
askmirror install both --provider openai-compatible \
  --base-url https://example.com/v1 --model YOUR_MODEL --key-env ASKMIRROR_API_KEY
```

OpenAI uses [Responses with structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs/) and `store: false` with `gpt-4.1-mini` by default. Anthropic uses [Messages with structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and defaults to `claude-haiku-4-5-20251001`. Override either with `--model` and a model supporting the same format. Both official endpoints are fixed. Compatible services must accept Bearer authentication and Chat Completions with JSON mode. AskMirror appends `/chat/completions` to the API root. Use `--response-format json_schema` for compatible services supporting strict schemas. Remote hosts require HTTPS. HTTP is only allowed for loopback. Redirects are never followed.

**Privacy and cost**. API classification sends the current prompt, including any code or secrets it contains, to the chosen service twice. A third call resolves disagreements. These calls may incur charges, including for previews. The provider's retention policies apply. Previous messages are excluded by default in API mode. Use `askmirror install codex --context` to include the last turn, or `--no-context` to disable it.

Pass only the variable name to `--key-env`. Dedicated keys and variable names are recommended. The key value stays out of AskMirror configuration, logs and reports. Desktop clients may not inherit your shell's environment. Install and status only check key availability in the current environment. To test a saved profile with a synthetic prompt, run `askmirror classify --source codex "Why use an index?"`. This contacts the selected service without recording a journal entry.

**Local mode** is the default for new installations. Start [Ollama](https://ollama.com/download) and download the model (about 2.5 GB). Keep Ollama running for inference.

```sh
ollama pull qwen3:4b-instruct
askmirror install both --provider ollama
```

Explicitly selecting a provider resets that profile to the chosen provider's defaults, including context. Omitting the provider preserves each client's saved settings. To switch one client back to local classification, run `askmirror install codex --provider ollama`.

### Activate the hooks

Restart the client. In Codex use `/hooks` in the CLI or **Settings → Hooks** on desktop to review and trust the `UserPromptSubmit` handler pointing to `askmirror.pyz`. In Claude Code start a fresh session in a trusted workspace. Send a question, then check `askmirror recent`. The status command checks configuration and cannot determine whether a client has granted trust.

## Review

```sh
askmirror report --demo --lang en
askmirror report --lang en
askmirror stats --days 30 --source codex --json
askmirror recent --limit 10
askmirror recent --review
askmirror label 12 correction
askmirror status
```

The open book shows the balance between learning and delegating. Denser pages indicate a higher share. Choose a bar, tap the arrows next to the daily breakdown or use the arrow keys to inspect a day. Switch languages or toggle night mode in the header.

The HTML snapshot includes daily totals by client for the entire local journal. Use its filters to explore 7, 30 or 90 days. Regenerate to see newer data. Demo mode uses only synthetic counts.

| Example | Label | Role |
| --- | --- | --- |
| Why is this slow? | `question` | Teacher |
| You missed an edge case. | `correction` | Teacher |
| Could you refactor this? | `task` | Executor |
| Thanks! | `other` | Excluded from the two shares |

One primary label per nonempty text submission. The teacher share is (questions + corrections) / (questions + corrections + tasks). Ambiguous prompts, short replies and messages combining multiple intentions can be misclassified. Change a label using its local number. Ratios describe behavior and do not measure learning.

The selected model separately judges the speech act and the intended outcome. When the two judgments differ, a third pass sees only the dialogue. Two matching concrete labels are required. Unresolved disagreement, ambiguity, pending work, service failure and invalid model responses are marked Review. Review and Other are excluded from both shares. Multiple judgments by one model may still agree on an incorrect label. Run `python3 -m benchmarks.evaluate` from a checkout to test the local model on synthetic dialogues. See the [benchmark notes](../benchmarks/README.md). Labels assigned automatically by v0.1 remain inspectable but are excluded from current totals until manually confirmed.

## Privacy and limitations

The hook reads the current submission on stdin. With context enabled (the default for Ollama), it tries to recover the preceding user and assistant texts (last 400 and 850 characters respectively) from the final 256 KiB of the local session transcript. Use `askmirror install --no-context` to disable this. Ollama connects directly to 127.0.0.1. Set the local model and port via `askmirror install --provider ollama --model NAME --port 11434`. Profiles are saved separately in `~/.askmirror/model-codex.json` and `~/.askmirror/model-claude.json`. Older shared Ollama settings remain usable. The client and inference service may retain their own logs. Oversize input (dialogue payload above 6,800 bytes) goes to Review. Nothing is sent back to the host model and failed submissions are not stored for retries. Each record in `~/.askmirror/events.sqlite3` contains an incrementing ID, local timestamp with offset, source, label, classification method or review reason, and context flag. Review the daily activity patterns in a report before sharing.

The installer merges user-level `~/.codex/hooks.json` and `~/.claude/settings.json` and places a portable copy in `~/.askmirror/askmirror.pyz`. It respects `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and `ASKMIRROR_HOME`. Keep the Python interpreter used during installation. It rejects symlinked settings, malformed JSON and duplicate keys. No trust settings are modified.

Only submissions delivered by the local [Codex](https://developers.openai.com/codex/hooks/) and [Claude Code](https://code.claude.com/docs/en/hooks#userpromptsubmit) hooks are counted. Later failures, cancellations, automated submissions and resends can still count. No historical import. Missing hooks, managed policies and storage issues can cause gaps. A short-lived session that exits immediately can interrupt the asynchronous hook before a row is written or a decision is complete. Use `askmirror install codex --wait` or `askmirror install claude --wait` for short-lived sessions. This delays all submissions for that client until classification finishes or times out. Use `--no-wait` to restore background operation. Restart and review hook settings after changes. Run the installer again after an upgrade. Use `askmirror uninstall` **before** removing the CLI with `uv tool uninstall askmirror`. This keeps local data and provider settings. Review saved destinations with `install --dry-run` before reinstalling. Delete the dedicated data directory and any exported snapshots separately if you no longer need them.

[MIT license](../LICENSE) · [Newsreader and Noto Serif SC font licenses](../askmirror/FONTS.txt)
