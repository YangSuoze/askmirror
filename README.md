<h1 align="center"><img src="docs/cover.png" alt="AskMirror 问镜 · 你在向 AI 学习，还是把任务交给它？" width="100%"></h1>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="docs/guide.md">使用手册</a> ·
  <a href="benchmarks/README.md">分类评测</a> ·
  <a href="docs/README.en.md">English</a>
</p>

**AI 修好了这个 bug。下次再遇到，我能自己找到原因吗？**

![左边，开发者接连发出指令，逐项勾掉任务。右边，他追问原因，动手验证，再把自己的理解写进笔记。](docs/reflection.jpg)

说完「帮我改」，不妨再问一句「为什么这样改？」动手验证一下，再用自己的话讲清楚原因。

用**问镜**回顾这一周发给 Codex 和 Claude Code 的消息，看看提问、纠正和交代任务各有多少次。

## 快速开始

### 1. 安装问镜

用 [uv](https://docs.astral.sh/uv/) 安装命令行工具。macOS、Linux 和 Windows 共用以下命令，无需安装 Git。

```sh
uv tool install https://github.com/YangSuoze/askmirror/releases/download/v0.4.0/askmirror-0.4.0-py3-none-any.whl
```

已有 Python 3.9+ 也可以直接[下载单文件版](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz)。在下载目录执行后续命令时，把 `askmirror` 换成 `python3 askmirror.pyz`，Windows 用 `py -3 askmirror.pyz`。[全部下载与校验文件](https://github.com/YangSuoze/askmirror/releases/latest)

### 2. 启用消息记录

选择一种分类服务，运行对应的命令。只用一个客户端时，把 `both` 换成 `codex` 或 `claude`。

| 用哪种服务 | 先准备好 | 为两个客户端启用 |
| --- | --- | --- |
| 本地 Ollama | [下载模型](docs/guide.md#使用本机-ollama)并启动服务 | `askmirror install both --provider ollama` |
| OpenAI | `OPENAI_API_KEY` | `askmirror install both --provider openai` |
| Anthropic | `ANTHROPIC_API_KEY` | `askmirror install both --provider anthropic` |
| OpenAI 兼容接口 | 地址、模型名和密钥 | [设置自定义接口](docs/guide.md#使用-api) |

> **隐私与费用**　默认使用本地模型。启用 API 后，当前消息原文会发送给指定服务，通常每条调用 2 次，有分歧时调用第 3 次，可能计费。只有开启 `--context` 才会附上上一轮对话片段。[数据与隐私](docs/guide.md#隐私与数据)

### 3. 查看自己的第一份报告

重启客户端，按[启用说明](docs/guide.md#启用与验证)检查并信任钩子。问镜从启用后开始记录，不会导入历史对话。在 Codex 或 Claude Code 中发一条消息，等分类完成后运行以下命令。

```sh
askmirror recent          # 查看最近消息的分类
askmirror report          # 打开离线复盘页
askmirror stats --days 30 # 在终端查看最近 30 天
```

选择日期查看当天的分布，也可以按客户端筛选。报告只含每日汇总，重新运行命令即可更新。

---

[更新与卸载](docs/guide.md#更新与卸载) · [从源码运行](docs/guide.md#源码运行) · [发布指南](docs/release.md) · [MIT 许可](LICENSE)
