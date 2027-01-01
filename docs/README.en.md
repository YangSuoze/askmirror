<h1 align="center"><img src="cover-en.png" alt="AskMirror · Are you learning from AI or delegating to it?" width="100%"></h1>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="guide.en.md">Handbook</a> ·
  <a href="../benchmarks/README.md">Benchmarks</a> ·
  <a href="../README.md">中文</a>
</p>

**What’s clearer to me after a chat with AI?**

![On the left, someone gives AI instructions and checks off tasks. On the right, the same person asks why, compares two outcomes and sketches their thinking in a notebook.](reflection.jpg)

Try putting the answer in your own words. Wherever you get stuck, you’ve found your next question.

**AskMirror** helps you reflect on your week with Codex and Claude Code. See how often you asked a question, corrected an answer or handed off a task.

Check-ins like “Is it done yet?” have their own count and are excluded from both shares. Select a day in the chart to see matching local messages and timestamps. Reports contain message text, so check them before sharing.

## Quick start

If Codex or Claude Code has saved conversations on this device, you can review them as soon as you install AskMirror.

### 1. Install AskMirror

Install with [uv](https://docs.astral.sh/uv/) on macOS, Linux or Windows. No Git required.

```sh
uv tool install https://github.com/YangSuoze/askmirror/archive/refs/tags/v0.7.0.zip
```

Upgrading with uv? Replace `uv tool install` with `uv tool install --reinstall`, then repeat step 2.

Already have Python 3.9+? [Download askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz). From your downloads directory, replace `askmirror` in the commands below with `python3 askmirror.pyz` or `py -3 askmirror.pyz` on Windows. [All downloads and checksums](https://github.com/YangSuoze/askmirror/releases/latest) Release assets may lag behind the version above. Check with `python3 askmirror.pyz --version`.

### 2. Review your past week

Choose one row. Replace `both` with `codex` or `claude` for one client. Change `7` to `30`, `90` or `all` for a longer history.

| Classifier | Prerequisite | Install and import |
| --- | --- | --- |
| Local Ollama | [Start Ollama and download the model](guide.en.md#choose-a-classifier) | `askmirror install both --provider ollama --history 7 --lang en` |
| OpenAI | `OPENAI_API_KEY` | `askmirror install both --provider openai --history 7 --lang en` |
| Anthropic | `ANTHROPIC_API_KEY` | `askmirror install both --provider anthropic --history 7 --lang en` |
| OpenAI-compatible API | API root, model and key | [Custom setup](guide.en.md#choose-a-classifier) |

AskMirror groups locally saved messages by their original dates and opens a live report. Select a day to see how many questions you asked, how often you corrected an answer and how many tasks you handed off.

> **Privacy and cost**　Ollama runs locally. For API imports, check the message count, estimated requests and any available cost estimate before confirming. The service receives historical message text and may charge for one classification request per message. Previous turns are off by default for APIs. Use `--history skip` to skip the import. [Privacy and limitations](guide.en.md#privacy-and-limitations)

### 3. Keep your journal up to date

Restart your client and [review the hooks](guide.en.md#activate-the-hooks) to log new submissions automatically. If no local history is available, send a message and wait for classification before opening your report.

```sh
askmirror report --lang en            # Open the live report
askmirror import both --all --dry-run # Count available messages without calling a model
askmirror import both --all --lang en # Import all available history, skipping known messages
```

[Batching, deduplication and resuming](guide.en.md#import-history) · [Reviewing labels](guide.en.md#review)

---

[Usage and removal](guide.en.md) · [Benchmarks](../benchmarks/README.md) · [Release guide](release.md) · [MIT license](../LICENSE)
