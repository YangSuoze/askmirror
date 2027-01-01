<h1 align="center"><img src="docs/cover.png" alt="AskMirror 问镜 · 你在向 AI 学习，还是把任务交给它？" width="100%"></h1>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="docs/guide.md">使用手册</a> ·
  <a href="benchmarks/README.md">分类评测</a> ·
  <a href="docs/README.en.md">English</a>
</p>

**和 AI 聊完，我想明白了什么？**

![左边，一个人接连给 AI 下指令，逐项勾掉任务。右边，同一个人追问原因，对比两种结果，在笔记本上画出自己的思路。](docs/reflection.jpg)

读完 AI 的回答，试着用自己的话讲一遍。讲不清的地方，正好可以接着问。

用**问镜**回顾这一周发给 Codex 和 Claude Code 的消息，看看提问、纠正和交代任务各有多少次。

“做完了吗？”这类进度确认会单独计数，不计入学习或委托的占比。点击每日柱状图可查看当日消息和发送时间。报告包含可匹配的本地消息原文，分享前请检查内容。

## 快速开始

本机还留着 Codex 或 Claude Code 的对话吗？安装时就能用这些消息生成第一份复盘，无需等一周。

### 1. 安装问镜

用 [uv](https://docs.astral.sh/uv/) 安装命令行工具。macOS、Linux 和 Windows 共用以下命令，无需安装 Git。

```sh
uv tool install https://github.com/YangSuoze/askmirror/archive/refs/tags/v0.7.0.zip
```

已用 uv 安装旧版？把上面的 `uv tool install` 换成 `uv tool install --reinstall`，再运行第 2 步。

已有 Python 3.9+ 也可以直接[下载单文件版](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz)。发行附件可能晚于上方版本，下载后请用 `python3 askmirror.pyz --version` 确认。在下载目录执行后续命令时，把 `askmirror` 换成 `python3 askmirror.pyz`，Windows 用 `py -3 askmirror.pyz`。[全部下载与校验文件](https://github.com/YangSuoze/askmirror/releases/latest)

### 2. 导入过去一周，打开第一份复盘

选一行执行。只用一个客户端时，把 `both` 换成 `codex` 或 `claude`。把 `7` 换成 `30`、`90` 或 `all` 可以回顾更长时间。

| 分类服务 | 先准备好 | 安装并导入 |
| --- | --- | --- |
| 本机 Ollama | [启动服务并下载模型](docs/guide.md#使用本机-ollama) | `askmirror install both --provider ollama --history 7` |
| OpenAI | `OPENAI_API_KEY` | `askmirror install both --provider openai --history 7` |
| Anthropic | `ANTHROPIC_API_KEY` | `askmirror install both --provider anthropic --history 7` |
| OpenAI 兼容接口 | 地址、模型名和密钥 | [设置自定义接口](docs/guide.md#使用-api) |

问镜会按原发送日期整理本机保留的消息，分类完成后自动打开实时报告。页面打开期间，新记录会自动显示。点击某一天，看看自己问了多少次、纠正了几次，又交代了多少项任务。

> **隐私与费用**　Ollama 在本机运行。使用 API 时，问镜会先显示待导入条数、预计请求量和可用的费用估算。确认后，服务商会收到历史消息原文，每条消息只发起一次分类请求，可能计费。API 默认不附带上一轮对话。想跳过导入，可用 `--history skip`。[数据与隐私](docs/guide.md#隐私与数据)

### 3. 继续记录和复盘

重启客户端，按[启用说明](docs/guide.md#启用与验证)检查并信任钩子，之后的新消息会自动记录。没有本地历史时，发出第一条消息并等分类完成即可查看报告。

```sh
askmirror report                       # 打开自动更新的本机报告
askmirror report --snapshot            # 打开离线快照
askmirror import both --all --dry-run  # 先看可补录多少条，不调用模型
askmirror import both --all            # 补录全部可用历史，跳过已记录的消息
```

[分批导入、去重与中断续传](docs/guide.md#导入历史记录) · [修改分类](docs/guide.md#统计口径)

---

[更新与卸载](docs/guide.md#更新与卸载) · [从源码运行](docs/guide.md#源码运行) · [发布指南](docs/release.md) · [MIT 许可](LICENSE)
