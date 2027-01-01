<h1 align="center"><img src="cover-en.png" alt="AskMirror · Are you learning from AI or delegating to it?" width="100%"></h1>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="guide.en.md">Handbook</a> ·
  <a href="../benchmarks/README.md">Benchmarks</a> ·
  <a href="../README.md">中文</a>
</p>

**AI fixed the bug. Could I find the cause myself next time?**

![On the left, a developer sends instructions and checks off tasks. On the right, he asks why, compares two outcomes and sketches the reasoning in a notebook.](reflection.jpg)

Follow “fix this” with “why does that work?” Test the fix, then try explaining it in your own words.

**AskMirror** helps you reflect on your week with Codex and Claude Code. See how often you asked a question, corrected an answer or handed off a task.

## Quick start

### 1. Install AskMirror

Install with [uv](https://docs.astral.sh/uv/) on macOS, Linux or Windows. No Git required.

```sh
uv tool install https://github.com/YangSuoze/askmirror/releases/download/v0.4.0/askmirror-0.4.0-py3-none-any.whl
```

Already have Python 3.9+? [Download askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz). From your downloads directory, replace `askmirror` in the commands below with `python3 askmirror.pyz` or `py -3 askmirror.pyz` on Windows. [All downloads and checksums](https://github.com/YangSuoze/askmirror/releases/latest)

### 2. Enable message tracking

Choose one service and run its setup command. To configure just one client, replace `both` with `codex` or `claude`.

| Service | Prerequisite | Enable for both clients |
| --- | --- | --- |
| Local Ollama | [Download and run the model](guide.en.md#choose-a-classifier) | `askmirror install both --provider ollama` |
| OpenAI | `OPENAI_API_KEY` | `askmirror install both --provider openai` |
| Anthropic | `ANTHROPIC_API_KEY` | `askmirror install both --provider anthropic` |
| OpenAI-compatible API | API root, model and key | [Custom setup](guide.en.md#choose-a-classifier) |

> **Privacy and cost**　Local inference is the default. API mode sends the current message to your chosen service twice, with a third request for disagreements. These calls may incur charges. Only `--context` adds the previous turn in API mode. [Privacy and limitations](guide.en.md#privacy-and-limitations)

### 3. Open your first report

Restart your client and [review the hooks](guide.en.md#activate-the-hooks). AskMirror only records new submissions after activation. Send a message in Codex or Claude Code, wait for classification, then run the following commands.

```sh
askmirror recent
askmirror report --lang en
askmirror stats --days 30
```

Select a day to inspect its breakdown or filter by client. The offline report contains daily totals only. Run the command again to refresh it.

---

[Usage and removal](guide.en.md) · [Benchmarks](../benchmarks/README.md) · [Release guide](release.md) · [MIT license](../LICENSE)
