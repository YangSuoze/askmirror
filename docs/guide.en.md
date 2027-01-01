# AskMirror handbook

[Back to overview](README.en.md) · [中文手册](guide.md) · [Benchmarks](../benchmarks/README.md)

[Installation](#install) · [Choosing a classifier](#choose-a-classifier) · [History](#import-history) · [Hook setup](#activate-the-hooks) · [Review](#review) · [Privacy](#privacy-and-limitations)

## Install

Install the CLI from the release wheel with [uv](https://docs.astral.sh/uv/).

```sh
uv tool install https://github.com/YangSuoze/askmirror/archive/refs/tags/v0.7.0.zip
```

With Git installed, you can also install from source using `uv tool install git+https://github.com/YangSuoze/askmirror.git`.

If your shell cannot find the executable, run `uv tool update-shell` and restart the terminal. Alternatively, download [askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz) and replace `askmirror` with `python3 askmirror.pyz` in each command. On Windows, use `py -3 askmirror.pyz`. Requires Python 3.9 or newer with SQLite and no extra Python packages. Release assets may lag behind the version above. Check with `python3 askmirror.pyz --version`.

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
  --base-url https://example.com/v1 --model YOUR_MODEL --key-env ASKMIRROR_API_KEY --history 7 --lang en
```

OpenAI uses [Responses with structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs/) and `store: false` with `gpt-4.1-mini` by default. Anthropic uses [Messages with structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and defaults to `claude-haiku-4-5-20251001`. Override either with `--model` and a model supporting the same format. Both official endpoints are fixed. Compatible services must accept Bearer authentication and Chat Completions with JSON mode. AskMirror appends `/chat/completions` to the API root. Use `--response-format json_schema` for compatible services supporting strict schemas. Remote hosts require HTTPS. HTTP is only allowed for loopback. Redirects are never followed.

**Privacy and cost**. API classification sends the current prompt, including any code or secrets it contains, to the chosen service once. Classification requests, including trial classifications, may incur charges. The provider's retention policies apply. Previous messages are excluded by default in API mode. Use `askmirror install codex --context` to include the last turn, or `--no-context` to disable it.

Pass only the variable name to `--key-env`. Dedicated keys and variable names are recommended. The key value stays out of AskMirror configuration, logs and reports. Desktop clients may not inherit your shell's environment. Installation without import and status only check key availability in the current environment. To test a saved profile with a synthetic prompt, run `askmirror classify --source codex "Why use an index?"`. This contacts the selected service without recording a journal entry.

**Local mode** is the default for new installations. Start [Ollama](https://ollama.com/download) and download the model (about 2.5 GB). Keep Ollama running for inference.

```sh
ollama pull qwen3:4b-instruct
askmirror install both --provider ollama
```

Explicitly selecting a provider resets that profile to the chosen provider's defaults, including context. Omitting the provider preserves each client's saved settings. To switch one client back to local classification, run `askmirror install codex --provider ollama`.

### Import history

On first setup in an interactive terminal, choose `7`, `30`, `90`, `all` or `skip`. Enter selects the last seven calendar days including today. Unattended setup skips import unless you specify a range. Try `askmirror install both --history 30 --lang en` for one-step setup, import and review.

Use `import` independently to read local conversations without modifying hooks. It defaults to both clients, seven days and each client's saved settings, falling back to local Ollama. Provider, model and context overrides apply to this run only.

```sh
askmirror import both --all --dry-run
askmirror import codex --days 30 --lang en
askmirror import claude --days 90 --limit 50 --lang en
askmirror import both --all --provider ollama --no-open --lang en
```

- **Scope**　AskMirror reads local JSONL transcripts in `~/.codex/sessions/`, `~/.codex/archived_sessions/` and `~/.claude/projects/`, respecting `CODEX_HOME` and `CLAUDE_CONFIG_DIR`. It extracts recognized human text, skipping tools, system messages, subagents, duplicate representations, invalid timestamps, malformed or oversized lines (over 8 MiB) and symlinks. It does not read terminal input history, fetch cloud data or restore deleted conversations. Coverage depends on retention and client format. See the [Codex protocol](https://github.com/openai/codex/blob/main/codex-rs/protocol/src/protocol.rs) and [Claude Code application data](https://code.claude.com/docs/en/claude-directory#application-data).
- **Dates and context**　Timestamps are converted to your current local time zone. The same classifier handles imports and live submissions. Context may include the preceding turn in that session even if it predates the selected period. Use `--no-context` to disable it. The terminal summarizes the chosen period. The offline report includes the whole journal in 7, 30 or 90 day windows. All-time imports open a 90-day window. Page back for older entries. When the latest window is empty the report opens on the latest activity. Use `--no-open` to save without opening.
- **Costs**　`--dry-run` counts messages locally without writes, inference or credentials. API imports ask for separate confirmation before transmitting historical text. Declining leaves installed hooks in place. Only use `--allow-api` for unattended imports when you authorize transmission and potential charges. Reference USD rates per million input/output tokens are 0.40/1.60 for the [default OpenAI model](https://developers.openai.com/api/docs/models/gpt-4.1-mini) and 1/5 for the [default Anthropic model](https://platform.claude.com/docs/en/about-claude/pricing). Set `--price INPUT OUTPUT` for custom rates. Estimates assume 3 UTF-8 bytes per token, 100 extra input tokens and 12 output tokens per request, with one request per eligible message. Actual charges can exceed the estimate.
- **Resuming**　Each completed message is committed individually. Repeating the command skips previously imported messages and preserves manual edits. Separate submissions with identical text count separately. Live submissions are matched one-to-one by client and nearest timestamp within ten seconds, checking the session when available. Legacy rows without session hints, concurrent submissions and delayed hooks can cause misses or duplicates. After Ctrl+C or a service error, run `import` again. An interrupted message can incur charges again. Use `--limit` to process the newest unseen messages in batches.

### Activate the hooks

Restart the client. In Codex use `/hooks` in the CLI or **Settings → Hooks** on desktop to review and trust the `UserPromptSubmit` handler pointing to `askmirror.pyz`. In Claude Code start a fresh session in a trusted workspace. Send a question, then check `askmirror recent`. The status command checks configuration and cannot determine whether a client has granted trust.

## Review

Select a day in the chart to see its messages and timestamps, then use the category tabs to filter them. AskMirror matches recorded entries to local transcripts when generating a report. Entries without an available match are marked accordingly.

```sh
askmirror report --lang en
askmirror stats --days 30 --source codex --json
askmirror recent --limit 10
askmirror label 12 correction
askmirror status
```

![Report layout with synthetic data](preview-en.png)

The open book shows the balance between learning and delegating. Denser pages indicate a higher share. Choose a bar, tap the arrows next to the daily breakdown or use the arrow keys to inspect a day. Switch languages or toggle night mode in the header.

The live report updates automatically while open. Its local server listens only on 127.0.0.1 and uses a random access token. Keep the page address private. Run `askmirror report --snapshot` to open an offline HTML snapshot instead. Snapshots do not update automatically.

| Example | Label | Role |
| --- | --- | --- |
| Why split this into two steps? | `question` | Teacher |
| You said it was finished, but the last section is blank. | `correction` | Teacher |
| Please finish the last section. | `task` | Executor |
| Any updates? Is it done yet? | `status` | Excluded from the two shares |
| Thanks! | `other` | Excluded from the two shares |

One primary label per nonempty text submission. The teacher share is (questions + corrections) / (questions + corrections + tasks). Check-ins about progress, completion or time remaining count toward the total only. Upgrades preserve previous labels. Use `askmirror label 12 status` to mark entry 12 as a check-in. Ambiguous prompts, short replies and messages combining multiple intentions can be misclassified. Ratios describe behavior and do not measure learning.

The model considers what the user wants from the assistant and returns one label in a single pass. Other includes replies, unclear messages and entries that could not be classified. Both shares exclude Check-ins and Other. Use `askmirror recent` to see why a classification failed. Upgrades count previously unresolved entries as Other without sending historical text for inference. Run `python3 -m benchmarks.evaluate` from a checkout to test the local model on synthetic dialogues. See the [benchmark notes](../benchmarks/README.md). Labels assigned automatically by v0.1 remain inspectable but are excluded from current totals until manually confirmed.

## Privacy and limitations

The hook reads the current submission on stdin. With context enabled (the default for Ollama), it tries to recover the preceding user and assistant texts (last 400 and 850 characters respectively) from the final 256 KiB of the local session transcript. Use `askmirror install --no-context` to disable this. AskMirror connects directly to Ollama on 127.0.0.1. Before inference, a metadata check sends only the model name to verify it runs locally. Set the local model and port via `askmirror install --provider ollama --model NAME --port 11434`. Profiles are saved separately in `~/.askmirror/model-codex.json` and `~/.askmirror/model-claude.json`. Older shared Ollama settings remain usable. The client and inference service may retain their own logs. Oversize input (dialogue payload above 6,800 bytes) counts as Other. Nothing is sent back to the host model and failed submissions are not stored for retries. Each record in `~/.askmirror/events.sqlite3` contains an incrementing ID, local timestamp with offset, source, label, classification method or error reason, and context flag. Deduplication also stores a digest derived from message metadata and a per-entry session hint for live hooks. No original messages, message text hashes, raw session identifiers or paths are kept in the journal. Reports include message text recovered from local transcripts and timestamps for all dates and sources. Filters only affect what is displayed. Check sensitive content before sharing the report.

The installer merges user-level `~/.codex/hooks.json` and `~/.claude/settings.json` and places a portable copy in `~/.askmirror/askmirror.pyz`. It respects `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and `ASKMIRROR_HOME`. Keep the Python interpreter used during installation. It rejects symlinked settings, malformed JSON and duplicate keys. No trust settings are modified.

Live submissions come from local [Codex](https://developers.openai.com/codex/hooks/) and [Claude Code](https://code.claude.com/docs/en/hooks#userpromptsubmit) hooks. Later failures, cancellations, automated submissions and resends can still count. Missing hooks, managed policies and storage issues can cause gaps. A short-lived session that exits immediately can interrupt the asynchronous hook before a row is written or a decision is complete. Use `askmirror install codex --wait` or `askmirror install claude --wait` for short-lived sessions. This delays all submissions for that client until classification finishes or times out. Use `--no-wait` to restore background operation. Restart and review hook settings after changes. Run the installer again after an upgrade. Use `askmirror uninstall` **before** removing the CLI with `uv tool uninstall askmirror`. This keeps local data and provider settings. Review saved destinations with `install --dry-run` before reinstalling. Delete the dedicated data directory and any exported snapshots separately if you no longer need them.

[MIT license](../LICENSE) · [Newsreader and Noto Serif SC font licenses](../askmirror/FONTS.txt)
