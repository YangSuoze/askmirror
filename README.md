# AskMirror · 问镜

[English](docs/README.en.md) · [发布指南](docs/release.md)

这周你问了 AI 多少个问题，纠正过它几次，又直接交给它多少项任务？

AskMirror 在本机统计你发给 Codex 和 Claude Code 的消息。它用中英文规则判断意图，只保存分类结果和必要的统计信息。无需 API 密钥、额外模型或后台服务。

![示例数据，按来源和时间查看提问、纠正、需求与其他消息](docs/preview.png)

## 快速开始

### 从 GitHub 安装

已有 [uv](https://docs.astral.sh/uv/) 和 Git 时，在终端执行以下两行。

```sh
uv tool install git+https://github.com/YangSuoze/askmirror.git
askmirror install
```

默认同时配置两个客户端。只用其中一个，可以把第二行换成 `askmirror install codex` 或 `askmirror install claude`。加 `--dry-run` 可先看将要写入的命令和配置路径。若终端找不到 `askmirror`，执行 `uv tool update-shell` 后重开终端。

### 下载单文件

已有 Python 3.9+ 时，从 [Releases](https://github.com/YangSuoze/askmirror/releases/latest) 下载 `askmirror.pyz`，在下载目录运行以下命令。这也是免装 uv、Git 和第三方包的方式。

```sh
python3 askmirror.pyz install
python3 askmirror.pyz report --demo
```

Windows 可将 `python3` 换成 `py -3`。下文的 `askmirror` 命令都可以换成 `python3 askmirror.pyz`。安装时会把运行文件复制到 `~/.askmirror/askmirror.pyz`，可从这个固定位置继续运行。保留安装时所用的 Python 环境。

## 启用与验证

1. 重启客户端。Codex CLI 输入 `/hooks`，桌面版可在设置的 Hooks 页查看。审核并信任指向 `askmirror.pyz` 的 `UserPromptSubmit` 命令。Claude Code 请在已信任的工作目录开启新会话，可用 `/hooks` 查看配置。
2. 发一条消息，例如“为什么要用索引？”。运行 `askmirror recent`，确认最新记录显示对应客户端和“提问”。
3. 运行 `askmirror report` 打开本地报告。选择 7、30、90 天，切换客户端或点选某一天。报告是生成时的快照，重新运行命令可更新。

```sh
askmirror status                       # 检查配置路径和最近记录
askmirror stats                        # 最近 7 个自然日，含今天
askmirror stats --days 30 --source codex
askmirror stats --all --json
askmirror report --demo                # 预览模拟数据，不写入记录
askmirror report --no-open             # 只生成文件
askmirror classify "能帮我加个测试吗？"  # 试分类，不写入记录
askmirror recent --limit 5             # 按编号查看时间、来源和标签
askmirror label 12 correction          # 将第 12 条改成纠正
```

## 统计口径

每条非空文字提交只记一个主要意图。同一条消息里问了三个问题也只计一条提问。用 `label` 可把某条记录改成下列任意一个英文标签。

| 消息示例 | 标签 | AI 的角色 |
| --- | --- | --- |
| 为什么这个查询没走索引？ | 提问 `question` | 老师 |
| 你看错了，这里是联合索引。请重新分析。 | 纠正 `correction` | 老师 |
| 能帮我给这张表加个索引吗？ | 需求/命令 `task` | 执行者 |
| 好的，谢谢！ | 其他 `other` | 单列 |

**老师占比** = (提问 + 纠正) ÷ (提问 + 纠正 + 需求/命令)。执行者占比使用同一个分母。分母为 0 时显示“—”。

分类器先查找明确的纠正语句，再识别求知表达和请求动作，最后才用问号等较弱的线索。未命中、寒暄和难判断的内容归入其他。规则只分析前 32,768 个字符，尽量忽略代码块、块引用和编辑器附带的上下文。省略句、反问、混合意图以及缺少上文的消息可能误判。

这个比例适合回顾自己的使用习惯。一次纠正也可能源于模型失误，一次委托也可能伴随学习。复盘时可以挑一条纠正过的消息，试着说清楚自己是怎么发现问题的。

## 隐私与数据

- 只处理启用后客户端交给钩子的事件，不扫描历史会话，不读取附件，不联网分类。原文只在当前进程内处理，AskMirror 不会将它、文件路径、会话 ID 或原文摘要写入统计库。客户端自身的日志和数据策略独立适用。
- SQLite 库 `~/.askmirror/events.sqlite3` 只保存自增编号、带时区的提交时间、来源、标签和手动改动标记。日期按提交时的本地自然日统计。可用 `ASKMIRROR_HOME` 指定专用目录，安装和查看时保持一致。
- `report.html` 含所有日期和来源的按日汇总，筛选只影响显示。分享前请注意使用频率也可能透露个人作息。`demo.html` 完全使用模拟数据。
- 默认合并 `~/.codex/hooks.json` 与 `~/.claude/settings.json`，支持 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。安装器会保留其他设置和钩子，按标准 JSON 重新排版，遇到无效 JSON、重复键或配置文件符号链接时停止。不会自动授予信任。
- 钩子静默退出，不向模型注入内容。统计的是客户端触发的文本提交，包括随后被取消、被拦截或请求失败的提交。重发会再计一次。自动化工具触发的同类事件也可能计入。图片单独发送、客户端未触发钩子、受管理策略限制、数据库写入失败等场景可能漏记。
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
```

[MIT 许可](LICENSE)。欢迎提供已脱敏的误判示例和预期标签。
