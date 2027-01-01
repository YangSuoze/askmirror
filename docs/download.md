## 问镜 0.7.0 · 自动更新的复盘报告

从 Codex 和 Claude Code 本机保留的会话生成复盘。打开实时报告后，新记录会自动显示，无需反复生成。点击每日柱状图，按提问、纠正、需求、进度确认或其他分类查看消息和发送时间。每条消息只进行一次语义分类。进度确认不计入学习与委托占比。安装时可导入最近 7、30、90 天或全部历史。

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

实时报告只在本机提供，地址含随机访问凭据，请勿分享。离线快照包含可从本机匹配到的消息原文，分享前请先检查内容。重启客户端并审核钩子，之后的新消息会自动记录。用 `python3 askmirror.pyz report` 刷新报告。已安装旧版的用户请更新程序，再次执行 `install` 来更新钩子。

**使用 API**　[配置 OpenAI、Anthropic 或兼容接口](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.md#使用-api)。导入前会显示预估请求量和可用的费用估算。确认后才会发送历史消息原文，每条消息只发起一次分类请求，可能计费。实际费用以服务商账单为准。

## Review your existing conversations

Import locally retained Codex and Claude Code transcripts, preserve original dates and resume interrupted imports. Select a day in the chart and filter messages by category. The live report updates automatically and is served only on your computer. Its address contains an access token, so keep it private. Offline snapshots contain matched message text, so check them before sharing. Preview locally with `python3 askmirror.pyz import both --all --dry-run`. With the default Ollama model ready, run `python3 askmirror.pyz install both --history 7 --lang en`. To upgrade, install the new version and run setup again. [Quick start](https://github.com/YangSuoze/askmirror/blob/main/docs/README.en.md#quick-start)

API imports require confirmation before sending historical text. Each message can incur one classification request. Estimated charges may differ from your bill.

- **askmirror.pyz** runs with Python 3.9+ on macOS, Linux and Windows.
- **.whl** installs the `askmirror` command with uv or pipx.
- **demo.html** is an optional offline layout sample with synthetic counts.
- **SHA256SUMS** verifies the three downloads.
