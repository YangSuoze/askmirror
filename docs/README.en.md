<h1 align="center"><img src="cover-en.png" alt="AskMirror · Are you learning from AI or delegating to it?" width="100%"></h1>

<p align="center">
  <a href="#quick-start">Quick start</a>　·　
  <a href="guide.en.md">Handbook</a>　·　
  <a href="../benchmarks/README.md">Benchmarks</a>　·　
  <a href="../README.md">中文</a>
</p>

**AskMirror** looks at how you use Codex and Claude Code. Pick a week, 30 days or 90 days and see how often you asked a question, corrected an answer or handed off a task.

![Sample journal comparing learning and delegating, followed by daily message counts](preview-en.png)

In this example, **61 questions and 18 corrections** count toward learning. **60 tasks** count toward delegation. Seven other or unresolved messages sit outside both shares, so the percentages use 139 of the 146 messages.

## Quick start

[Download the offline demo](https://github.com/YangSuoze/askmirror/releases/latest/download/demo.html) and open it in your browser. It uses synthetic counts and requires no installation or credentials.

Install with [uv](https://docs.astral.sh/uv/) on macOS, Linux or Windows. No Git required.

```sh
uv tool install https://github.com/YangSuoze/askmirror/releases/download/v0.4.0/askmirror-0.4.0-py3-none-any.whl
askmirror report --demo --lang en
```

Already have Python 3.9+? [Download askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz). Run `python3 askmirror.pyz report --demo --lang en` from your downloads directory. Replace `askmirror` in subsequent commands with `python3 askmirror.pyz` or `py -3 askmirror.pyz` on Windows. [All downloads and checksums](https://github.com/YangSuoze/askmirror/releases/latest)

### Choose a classifier

| Service | Prerequisite | Enable for both clients |
| --- | --- | --- |
| Local Ollama | [Download and run the model](guide.en.md#choose-a-classifier) | `askmirror install both --provider ollama` |
| OpenAI | `OPENAI_API_KEY` | `askmirror install both --provider openai` |
| Anthropic | `ANTHROPIC_API_KEY` | `askmirror install both --provider anthropic` |
| OpenAI-compatible API | API root, model and key | [Custom setup](guide.en.md#choose-a-classifier) |

Replace `both` with `codex` or `claude` to configure each client separately. Restart and [review your hooks](guide.en.md#activate-the-hooks).

> **Privacy and cost**　Local inference is the default. API mode sends the current message to your chosen service twice, with a third request for disagreements. These calls may incur charges. Only `--context` adds the previous turn in API mode. [Privacy and limitations](guide.en.md#privacy-and-limitations)

### Open your journal

```sh
askmirror recent
askmirror report --lang en
askmirror stats --days 30
```

Select a day to inspect its breakdown or filter by client. The offline report contains daily totals only. Run the command again to refresh it.

## The same words can mean different things

“We agreed on port 8080.” If the assistant asked which port to use, you supplied **context**. If it claimed it had changed the port to 9000 as agreed, you offered a **correction**.

AskMirror asks a model to identify the speech act and the outcome you expect. Two judgments must agree before a label counts. Short replies can be tricky. Use `askmirror recent --review` to find unresolved entries and `askmirror label 12 correction` to correct entry 12.

<details>
<summary><strong>Examples and calculations</strong></summary>

| Example | Intent | AI role |
| --- | --- | --- |
| Why was the index skipped? | Question | Teacher |
| You missed the composite index. | Correction | Teacher |
| Could you add an index? | Task | Executor |
| Thanks, I see. | Other | Separate |

Each submission gets at most one primary label. The learning share is (questions + corrections) divided by (questions + corrections + tasks). Other and unresolved messages are excluded. The shares describe usage patterns. They cannot measure learning outcomes.

</details>

---

[Usage and removal](guide.en.md) · [Benchmarks](../benchmarks/README.md) · [Release guide](release.md) · [MIT license](../LICENSE)
