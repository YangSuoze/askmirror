# AskMirror · 问镜

[English](docs/README.en.md) · [发布指南](docs/release.md)

这周你问了 AI 多少个问题，纠正过它几次，又直接交给它多少项任务？

AskMirror 在本机统计你发给 Codex 和 Claude Code 的消息。它让本地语言模型结合上一轮对话，判断你是在求知、纠正 AI，还是交给它一项任务。AskMirror 不保存消息原文，不需要 API 密钥。

![示例数据，按来源和时间查看提问、纠正、需求与其他消息](docs/preview.png)

## 快速开始

### 准备本地模型

安装并启动 [Ollama](https://ollama.com/download)，然后下载 [Qwen3 4B Instruct](https://ollama.com/library/qwen3:4b-instruct)（约 2.5 GB）。分类时请保持本地 Ollama 运行。只看示例报告无需准备模型。

```sh
ollama pull qwen3:4b-instruct
```

自定义模型请以实际评测为准。参见[本地评测结果与已知误判](benchmarks/README.md)。

### 从 GitHub 安装

已有 [uv](https://docs.astral.sh/uv/) 和 Git 时，在终端执行以下两行。

```sh
uv tool install git+https://github.com/YangSuoze/askmirror.git
askmirror install
```

默认同时配置两个客户端。只用其中一个，可以把第二行换成 `askmirror install codex` 或 `askmirror install claude`。加 `--dry-run` 可先看将要写入的命令和配置路径。若终端找不到 `askmirror`，执行 `uv tool update-shell` 后重开终端。

### 下载单文件

已有 Python 3.9+ 时，从 [Releases](https://github.com/YangSuoze/askmirror/releases/latest) 下载 `askmirror.pyz`，在下载目录运行以下命令。单文件版无需 uv、Git 和第三方 Python 包，自动分类仍需本地 Ollama。

```sh
python3 askmirror.pyz install
python3 askmirror.pyz report --demo
```

Windows 可将 `python3` 换成 `py -3`。下文的 `askmirror` 命令都可以换成 `python3 askmirror.pyz`。安装时会把运行文件复制到 `~/.askmirror/askmirror.pyz`，可从这个固定位置继续运行。保留安装时所用的 Python 环境。

## 启用与验证

1. 重启客户端。Codex CLI 输入 `/hooks`，桌面版可在设置的 Hooks 页查看。审核并信任指向 `askmirror.pyz` 的 `UserPromptSubmit` 命令。Claude Code 请在已信任的工作目录开启新会话，可用 `/hooks` 查看配置。
2. 发一条消息，例如“为什么要用索引？”。等后台推理结束后，运行 `askmirror recent`，确认最新记录显示对应客户端和“提问”。
3. 运行 `askmirror report` 打开本地报告。选择 7、30、90 天，切换客户端或点选某一天。报告是生成时的快照，重新运行命令可更新。

```sh
askmirror status                       # 检查钩子配置、本地模型和最近记录
askmirror stats                        # 最近 7 个自然日，含今天
askmirror stats --days 30 --source codex
askmirror stats --all --json
askmirror report --demo                # 预览模拟数据，不写入记录
askmirror report --no-open             # 只生成文件
askmirror classify "能帮我加个测试吗？"  # 试分类，不写入记录
askmirror recent --review              # 查看待复核原因
askmirror recent --limit 5             # 按编号查看时间、来源和标签
askmirror label 12 correction          # 将第 12 条改成纠正
```

## 为什么要看上下文

同一句“我们定的是 8080”，既可能是在提供信息，也可能是在纠正 AI。可用两条命令做对照，试分类不会写入统计库。

```sh
askmirror classify "我们定的是 8080。" --previous "你们内部约定的端口是多少？"
askmirror classify "我们定的是 8080。" --previous "按你要求，我已经把默认端口从 8000 改成了 9000。"
```

模型分别判断本次发言的主要意图和用户期待的结果。两次判断使用不同指令，第二次看不到第一次的输出。如果两次判断不同，模型会在看不到前两次结论的情况下再判一次。至少两次给出相同的明确标签才会自动归类。各次调用使用同一个模型，可能一起犯错。实际表现可用[公开的合成样例](benchmarks/dialogues.json)和[评测脚本](benchmarks/evaluate.py)复测。

## 统计口径

每条非空文字提交最多记一个主要意图。同一条消息里问了三个问题也只计一条提问。用 `label` 可把某条记录改成下列任意一个英文标签。

| 消息示例 | 标签 | AI 的角色 |
| --- | --- | --- |
| 为什么这个查询没走索引？ | 提问 `question` | 老师 |
| 你看错了，这里是联合索引。请重新分析。 | 纠正 `correction` | 老师 |
| 能帮我给这张表加个索引吗？ | 需求/命令 `task` | 执行者 |
| 好的，谢谢！ | 其他 `other` | 单列 |

**老师占比** = (提问 + 纠正) ÷ (提问 + 纠正 + 需求/命令)。执行者占比使用同一个分母。其他和待复核都不参与两个占比，分母为 0 时显示“—”。

**待复核** 表示尚未完成、模型无法判断、复判后仍无一致结论、模型离线、输入过长或回答格式异常。运行 `askmirror recent --review`，按时间和来源对照客户端中的原消息，再用 `askmirror label 编号 标签` 确认分类。标为“模型复判”的记录经过第三次判断，有需要时也可检查。用户的标注优先于后来返回的模型结果。原文不会排队写入磁盘，推理失败后也不会自动重放。

版本 0.2 首次打开旧数据库时会保留历史编号和你手动确认的标签。旧版自动标签在 `recent` 中标为旧版，单独统计，不与语义分类混算。可以逐条手动复核。

这个比例适合回顾自己的使用习惯。一次纠正也可能源于模型失误，一次委托也可能伴随学习。复盘时可以挑一条纠正过的消息，试着说清楚自己是怎么发现问题的。

## 隐私与数据

- 只统计启用后客户端交给钩子的事件。默认尝试读取本次会话文件末尾 256 KiB 内的上一轮对话，最多取上一条用户消息末尾 400 字符和助手回答末尾 850 字符。跳过工具调用、思考字段和系统消息。会话文件格式变化或没有上下文时，只判断本条。要完全关闭上文读取，执行 `askmirror install --no-context`。用 `--context` 恢复。
- AskMirror 只连接本机 `127.0.0.1` 上的 Ollama 服务，默认端口 11434。模型服务会收到本条文本和启用的上下文，请使用可信的本地服务。不会调用托管 API、读取聊天客户端的凭证或回退到关键词。客户端和模型服务的日志策略各自独立。试分类中敏感内容可从标准输入传入，避免写入 shell 命令历史。
- 可用 `askmirror install --model 模型名 --port 端口号` 指定已下载、支持结构化输出的本地指令模型。两个客户端共用 `~/.askmirror/model.json`，不支持云模型。默认上下文窗口为 8192 tokens，任一输入的对话数据超过 6800 字节时转待复核，避免无声截断。
- SQLite 库 `~/.askmirror/events.sqlite3` 只保存自增编号、带时区的时间、来源、标签、判断方式或待复核原因、是否有上文。不会保存原文、模型回复、会话 ID、项目路径或原文哈希。按提交时的本地日期统计，可用 `ASKMIRROR_HOME` 指定专用目录。
- `report.html` 含所有日期和来源的按日汇总，筛选只影响显示。分享前请注意使用频率也可能透露个人作息。`demo.html` 完全使用模拟数据。
- 默认合并 `~/.codex/hooks.json` 与 `~/.claude/settings.json`，支持 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。安装器会保留其他设置和钩子，按标准 JSON 重新排版，遇到无效 JSON、重复键或配置文件符号链接时停止。不会自动授予信任。
- 钩子以异步方式运行，静默退出，不向模型注入内容。统计的是客户端触发的文本提交，包括随后被取消、被拦截或请求失败的提交。重发会再计一次。自动化工具触发的同类事件也可能计入。图片单独发送、客户端未触发钩子、受管理策略限制、数据库写入失败等场景可能漏记。短命令行会话在异步任务结束前关闭时，记录可能停在“尚未完成”。
- 只覆盖支持该事件的本地客户端。远程主机、容器或 WSL 需要在实际运行客户端的环境里安装。参考 [Codex Hooks](https://developers.openai.com/codex/hooks/) 和 [Claude Code Hooks](https://code.claude.com/docs/en/hooks#userpromptsubmit)。

## 更新与卸载

从 Git 更新时在终端运行以下命令。单文件用户只需下载新版本，再执行 `python3 askmirror.pyz install`。如只配置了一个客户端，更新时仍用相同目标。

```sh
uv tool install --reinstall git+https://github.com/YangSuoze/askmirror.git
askmirror install
```

先用 `askmirror uninstall` 移除两个客户端的钩子，重启客户端。支持指定 `codex` 或 `claude`。使用 uv 安装的用户随后可以运行 `uv tool uninstall askmirror`。卸载保留历史数据和本地运行文件。确认所有钩子都已移除，且不再需要记录后，可自行删除 AskMirror 的专用目录以及另存的报告。

## 源码运行

```sh
python3 -m askmirror report --demo
python3 -m unittest discover -s tests -v
python3 build.py
python3 -m benchmarks.evaluate  # 需运行本机 Ollama 和默认模型
python3 -m benchmarks.evaluate --set holdout
```

[MIT 许可](LICENSE)。欢迎提供已脱敏的误判示例和预期标签。
