## 问镜 0.5.0 · 第一次打开就能回顾过去的对话

从 Codex 和 Claude Code 本机保留的会话生成第一份真实复盘。安装时可选最近 7、30、90 天或全部历史。已导入的消息自动跳过，按原发送日期汇总，中断后可继续。

[快速安装](https://github.com/YangSuoze/askmirror#快速开始) · [历史导入说明](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.md#导入历史记录) · [English guide](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.en.md#import-history)

**已有 Python 3.9+**　下载下方的 `askmirror.pyz`。在下载目录执行以下命令，Windows 可将 `python3` 换成 `py -3`。

```sh
python3 askmirror.pyz import both --all --dry-run
```

**安装并打开复盘**　启动本机 [Ollama](https://ollama.com/download) 后执行以下命令。只用一个客户端时，把 `both` 换成 `codex` 或 `claude`。

```sh
ollama pull qwen3:4b-instruct
python3 askmirror.pyz install both --provider ollama --history 7
```

重启客户端并审核钩子，之后的新消息会自动记录。用 `python3 askmirror.pyz report` 刷新报告。已安装旧版的用户请更新程序，再次执行 `install` 来更新钩子。

**使用 API**　[配置 OpenAI、Anthropic 或兼容接口](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.md#使用-api)。导入前会显示预估请求量和可用的费用估算。确认后才会发送历史消息原文，每条可能产生 2 到 3 次调用费用。实际费用以服务商账单为准。

## Review your existing conversations

Import locally retained Codex and Claude Code transcripts, preserve original dates and resume interrupted imports. Preview locally with `python3 askmirror.pyz import both --all --dry-run`. With the default Ollama model ready, run `python3 askmirror.pyz install both --history 7 --lang en`. To upgrade, install the new version and run setup again. [Quick start](https://github.com/YangSuoze/askmirror/blob/main/docs/README.en.md#quick-start)

API imports require confirmation before sending historical text. Each message can incur two or three calls. Estimated charges may differ from your bill.

- **askmirror.pyz** runs with Python 3.9+ on macOS, Linux and Windows.
- **.whl** installs the `askmirror` command with uv or pipx.
- **demo.html** is an optional offline layout sample with synthetic counts.
- **SHA256SUMS** verifies the three downloads.
