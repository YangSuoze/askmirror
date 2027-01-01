<h1 align="center"><img src="docs/cover.png" alt="AskMirror 问镜 · 你在向 AI 学习，还是把任务交给它？" width="100%"></h1>

<p align="center">
  <a href="#快速开始">快速开始</a>　·　
  <a href="docs/guide.md">使用手册</a>　·　
  <a href="benchmarks/README.md">分类评测</a>　·　
  <a href="docs/README.en.md">English</a>
</p>

**问镜**帮你回顾发给 Codex 和 Claude Code 的消息。选一周、30 天或 90 天，看看自己问了多少次问题，纠正过 AI 几次，又直接交给它多少项任务。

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

## 同一句话，可能有两种意思

你说「我们定的是 8080」。如果 AI 刚问你端口是多少，你在**补充信息**。如果它刚说已经按要求改成了 9000，你在**纠正它**。

问镜让模型分别判断你在表达什么、期待 AI 做什么。至少两次判断给出相同的明确标签才会自动归类。模型也会误判，尤其是很短的回复。可以用 `askmirror recent --review` 查看待复核记录，用 `askmirror label 12 correction` 把第 12 条改成纠正。

<details>
<summary><strong>查看分类示例和计算方式</strong></summary>

| 你发出的消息 | 意图 | AI 的角色 |
| --- | --- | --- |
| 为什么查询没走索引？ | 提问 | 老师 |
| 你看错了，这里是联合索引。 | 纠正 | 老师 |
| 能帮我给表加个索引吗？ | 需求或命令 | 执行者 |
| 谢谢，明白了。 | 其他 | 单列 |

每次提交最多记一个主要意图。学习占比等于提问与纠正的总数除以提问、纠正与需求的总数。其他和待复核都不参与计算。这个比例能描述使用习惯，无法衡量学习成效。

[统计口径](docs/guide.md#统计口径) · [评测结果与已知误判](benchmarks/README.md)

</details>

---

[更新与卸载](docs/guide.md#更新与卸载) · [从源码运行](docs/guide.md#源码运行) · [发布指南](docs/release.md) · [MIT 许可](LICENSE)
