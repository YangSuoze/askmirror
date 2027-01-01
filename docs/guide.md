# 问镜使用手册

[返回首页](../README.md) · [English](guide.en.md) · [分类评测](../benchmarks/README.md)

[安装命令行工具](#安装命令行工具) · [使用 API](#使用-api) · [本机模型](#使用本机-ollama) · [导入历史](#导入历史记录) · [启用与验证](#启用与验证) · [统计口径](#统计口径) · [隐私与数据](#隐私与数据) · [更新与卸载](#更新与卸载)

## 安装命令行工具

用 [uv](https://docs.astral.sh/uv/) 安装 GitHub 上的发行包。

```sh
uv tool install https://github.com/YangSuoze/askmirror/archive/refs/tags/v0.7.0.zip
```

已安装 Git 时，也可以直接从源码安装，执行 `uv tool install git+https://github.com/YangSuoze/askmirror.git`。

若终端找不到 `askmirror`，执行 `uv tool update-shell` 后重开终端。

**单文件安装**　从 [发行页直接下载 askmirror.pyz](https://github.com/YangSuoze/askmirror/releases/latest/download/askmirror.pyz)，把下文的 `askmirror` 换成 `python3 askmirror.pyz`，Windows 可用 `py -3 askmirror.pyz`。需要带 SQLite 的 Python 3.9+，无需 uv、Git 或第三方 Python 包。安装后运行副本在 `~/.askmirror/askmirror.pyz`，请保留所用的 Python 环境。 发行附件可能晚于上方版本，可用 `python3 askmirror.pyz --version` 确认。

## 选择分类模型

`codex` 和 `claude` 指消息来自哪个客户端。`--provider` 决定把消息交给谁分类。两个客户端可以分别配置，也可以用 `both` 同时配置。加 `--dry-run` 可先查看目标地址、模型和钩子命令，不写入配置。

### 使用 API

无需安装 Ollama。先在运行 AskMirror 和客户端的环境中设置对应的密钥变量，按需选用下面的命令。

```sh
# 为 Codex 使用 OpenAI，读取 OPENAI_API_KEY
askmirror install codex --provider openai

# 为 Claude Code 使用 Anthropic，读取 ANTHROPIC_API_KEY
askmirror install claude --provider anthropic
```

| 选项 | 默认模型 | 接口和输出 |
| --- | --- | --- |
| `openai` | `gpt-4.1-mini` | [OpenAI Responses](https://developers.openai.com/api/docs/guides/structured-outputs/)，结构化输出，设置 `store: false` |
| `anthropic` | `claude-haiku-4-5-20251001` | [Anthropic Messages](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)，结构化输出 |
| `openai-compatible` | 自行指定 | Chat Completions，默认 JSON 对象模式 |

用 `--model` 可更换支持相应输出格式的模型。官方接口固定连接官方地址。如果你用第三方兼容服务，把下例中的地址和模型名换成服务商提供的值。默认读取 `ASKMIRROR_API_KEY`。

```sh
askmirror install both --provider openai-compatible \
  --base-url https://example.com/v1 --model YOUR_MODEL \
  --key-env ASKMIRROR_API_KEY --history 7
```

填 API 根地址，程序会追加 `/chat/completions`。服务需支持 Bearer 认证和 `response_format`，默认 `json_object`，支持严格结构化输出时可加 `--response-format json_schema`。远程地址必须使用 HTTPS。本机回环地址允许 HTTP。请确认服务地址可信，地址中不要包含密钥。

**费用和隐私**　API 模式会将当前消息原文发给所选服务，可能包含代码和敏感内容。每条消息最多发起一次分类请求，试分类也可能计费。API 分类默认只发送正在分类的这条消息。只有启用 `--context` 才会附带能读取到的上一轮对话片段。记录和报告留在本机，服务商的数据处理与日志保留政策另行适用。

**密钥**　`--key-env` 只填写环境变量名。建议为分类使用独立密钥和单独的变量，例如 `--key-env ASKMIRROR_OPENAI_KEY`。不要把密钥值写进命令或提交到仓库。图形客户端可能无法继承终端的变量。若终端试分类成功，但钩子提示缺少密钥，请检查启动客户端时的环境。跳过历史导入的安装和 `status` 只检查当前进程能否读取密钥，不调用云端 API。要验证授权和模型可用性，可用合成消息试一次。

```sh
askmirror status codex
askmirror classify --source codex "为什么要用索引？"
askmirror install codex --context        # 为已配置的模型启用上文
askmirror install codex --no-context     # 恢复只发当前消息
```

### 使用本机 Ollama

首次安装时不指定服务商，默认使用本机模型，无需 API 密钥。启动 [Ollama](https://ollama.com/download) 并下载 [Qwen3 4B Instruct](https://ollama.com/library/qwen3:4b-instruct)（约 2.5 GB）。本机模式默认启用上文，分类时保持 Ollama 运行。

```sh
ollama pull qwen3:4b-instruct
askmirror install both --provider ollama
```

从 API 切回本机也用 `--provider ollama`。重新运行 `install` 时，省略 `--provider` 会沿用各客户端保存的配置，明确指定则按所选服务的默认值重新配置。更换模型时建议用[公开样例复测](../benchmarks/README.md)。

## 导入历史记录

初次在交互式终端运行 `askmirror install` 时，可以输入 `7`、`30`、`90`、`all` 或 `skip`。直接回车选择近 7 个自然日，含今天。脚本环境默认跳过。也可以在安装命令里写明 `--history 30`，把配置、导入和打开复盘页合成一步。没有本地历史时，可以从启用后的第一条新消息开始。

已安装或只想回顾过去时，直接用 `import`。省略客户端默认扫描两边，省略时间默认最近 7 天。它沿用各自保存的分类设置，未配置时使用本地 Ollama。临时指定 `--provider`、`--model`、`--context` 等选项不会更改钩子和已保存设置。

```sh
askmirror import both --all --dry-run       # 只在本机预览，免密钥、无写入
askmirror import codex --days 30            # 只导入 Codex
askmirror import claude --days 90 --limit 50 # 先处理最近 50 条新消息
askmirror import both --all --provider ollama --no-open
```

- **范围**　读取 `~/.codex/sessions/`、`~/.codex/archived_sessions/` 和 `~/.claude/projects/` 的本地 JSONL 会话，支持 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。只提取可识别的用户文字，过滤工具结果、系统消息、子代理和同条消息的重复表示。跳过缺少有效时间的消息、损坏或超过 8 MiB 的行及符号链接。不会读取终端输入历史文件、联网取回或恢复已清理的会话。客户端格式或保留时长会影响覆盖范围。参考 [Codex 会话协议](https://github.com/openai/codex/blob/main/codex-rs/protocol/src/protocol.rs) 和 [Claude Code 本机数据](https://code.claude.com/docs/en/claude-directory#application-data)。
- **时间和上文**　按原时间戳转换到导入时的本地时区。历史和实时消息使用同一套模型分类。开启上文后，可能带入同一会话中早于起始日期的上一轮片段。加 `--no-context` 可关闭。导入结束显示所选时段的终端统计并打开全库报告。网页每次展示 7、30 或 90 天，全部导入时以 90 天打开，可往前翻页。若最近一段为空，自动定位到有记录的时段。`--no-open` 仅生成文件。
- **预览和费用**　`--dry-run` 不调用任何模型。API 导入在发送历史原文前另行确认，拒绝只取消本次导入。非交互执行须显式添加 `--allow-api` 才能发送。内置 [OpenAI 默认模型](https://developers.openai.com/api/docs/models/gpt-4.1-mini) 和 [Anthropic 默认模型](https://platform.claude.com/docs/en/about-claude/pricing) 的参考价，分别按每百万输入和输出 token 0.40 / 1.60 美元、1 / 5 美元估算。自定义模型可加 `--price 输入单价 输出单价`。估算按每 3 个 UTF-8 字节约 1 个 token，每条可分类的消息计一次请求，额外估算 100 个格式输入 token 和 12 个输出 token。实际账单可能超出估算。用 `--limit` 控制一次处理的条数。
- **去重和续传**　每完成一条就提交一次，重新运行跳过已保存的历史消息，保留手动标签。同一句话多次发送仍各算一次。与实时记录匹配时，同一客户端在前后 10 秒内按时间就近逐条匹配，有会话标记时还要匹配会话。旧版缺少标记、并发发送或钩子延迟时可能漏记或重复。服务出错或按 Ctrl+C 时，重新运行 `import` 可继续，未完成的那一条可能再次产生费用。带 `--limit` 重跑会继续下一批。

## 启用与验证

1. 重启客户端。Codex CLI 输入 `/hooks`，桌面版可在设置的 Hooks 页查看。审核并信任指向 `askmirror.pyz` 的 `UserPromptSubmit` 命令。Claude Code 请在已信任的工作目录开启新会话，可用 `/hooks` 查看配置。
2. 发一条消息，例如“为什么要用索引？”。等后台推理结束后，运行 `askmirror recent`，确认最新记录显示对应客户端和“提问”。
3. 运行 `askmirror report` 打开本地报告。选择 7、30、90 天，切换客户端或点选某一天。实时报告打开期间会自动更新，无需重新运行命令。

## 读懂报告

![复盘页布局，截图使用模拟数据](preview.png)

展开的书对应 AI 的两种角色。左页越密，提问和纠正的占比越高。右页越密，交给 AI 执行的需求和命令占比越高。精确比例印在书页两侧，手机上显示在书页下方。

按来源或时间筛选后，书页和每日分布会一起更新。选择柱子、点击日期旁的翻页按钮，或用左右方向键逐日查看消息原文及发送时间，再用消息类型标签筛选。问镜生成报告时从本机原会话匹配内容，原会话不可用的记录会提示未找到。右上角可切换语言和日夜配色，不会改变原始记录。

## 常用命令

```sh
askmirror status                       # 检查钩子配置、模型设置和最近记录
askmirror stats                        # 最近 7 个自然日，含今天
askmirror stats --days 30 --source codex
askmirror stats --all --json
askmirror report                       # 打开自动更新的实时报告
askmirror report --snapshot            # 生成并打开离线快照
askmirror report --no-open             # 只生成文件
askmirror classify --source codex "能帮我加个测试吗？"  # 使用 Codex 配置，不写入记录
askmirror recent --limit 5             # 按发送时间查看最近几条
askmirror label 12 correction          # 将第 12 条改成纠正
```

## 为什么要看上下文

同一句“我们定的是 8080”，既可能是在提供信息，也可能是在纠正 AI。下面的试分类默认使用本地 Ollama，不写入统计库。使用已配置的 API 时加上 `--source codex --context` 或 `--source claude --context`，两段文本都会发给服务商。

```sh
askmirror classify "我们定的是 8080。" --previous "你们内部约定的端口是多少？"
askmirror classify "我们定的是 8080。" --previous "按你要求，我已经把默认端口从 8000 改成了 9000。"
```

模型根据用户希望得到的回应判断本条消息的主要意图，一次返回一个标签。意图不明确时归入“其他”，不会重复推理。实际表现可用[公开的合成样例](../benchmarks/dialogues.json)和[评测脚本](../benchmarks/evaluate.py)复测。

## 统计口径

每条非空文字提交最多记一个主要意图。同一条消息里问了三个问题也只计一条提问。用 `label` 可把某条记录改成下列任意一个英文标签。

| 消息示例 | 标签 | AI 的角色 |
| --- | --- | --- |
| 为什么要把这两步分开？ | 提问 `question` | 老师 |
| 你说写完了，可最后一节还是空的。 | 纠正 `correction` | 老师 |
| 请把最后一节补上。 | 需求/命令 `task` | 执行者 |
| 现在进度怎么样了？做完了吗？ | 进度确认 `status` | 单列 |
| 好的，谢谢！ | 其他 `other` | 单列 |

**老师占比** = (提问 + 纠正) ÷ (提问 + 纠正 + 需求/命令)。执行者占比使用同一个分母。进度确认和其他只计入消息总数，分母为 0 时显示“—”。

只想知道工作到了哪一步、是否完成、还要等多久，记为进度确认。追问原因、指出具体遗漏或要求继续做，会按主要意图分别归为提问、纠正或需求。已有记录不会在升级时自动重判。可用 `askmirror label 12 status` 把第 12 条改为进度确认。

**其他** 包括普通回应、意图不清和未能分类的消息。实时记录遇到模型离线、超时或输入过长等情况时，`askmirror recent` 会显示具体原因。旧版中没有明确分类的记录也归入其他，升级时不会自动把历史消息发给模型。要更改分类，使用 `askmirror label 编号 标签`。手动标注优先于后来返回的模型结果。

从早期版本升级时会保留 0.2 的历史编号、语义分类和手动标签。0.1 的自动标签在 `recent` 中标为旧版，单独统计，不与语义分类混算。可用 `label` 手动调整。

这个比例适合回顾自己的使用习惯。一次纠正也可能源于模型失误，一次委托也可能伴随学习。复盘时可以挑一条纠正过的消息，试着说清楚自己是怎么发现问题的。

## 隐私与数据

- 实时记录来自启用后客户端交给钩子的事件。钩子启用上文时尝试读取本次会话文件末尾 256 KiB 内的上一轮对话，最多取上一条用户消息末尾 400 字符和助手回答末尾 850 字符。跳过工具调用、思考字段和系统消息。会话文件格式变化或没有上下文时，只判断本条。要完全关闭上文读取，执行 `askmirror install --no-context`。用 `--context` 恢复。
- 本地模式直接连接 `127.0.0.1` 上的 Ollama，默认端口 11434。分类前先用模型名称检查模型是否运行在本机，这一步不发送对话内容。用 `askmirror install codex --provider ollama --model 模型名 --port 端口号` 指定已下载的本地指令模型。Ollama 上下文窗口为 8192 tokens。所有模式下，任一输入的对话数据超过 6800 字节就计入其他，避免无声截断。
- 两个客户端分别使用 `~/.askmirror/model-codex.json` 和 `~/.askmirror/model-claude.json`。尚未单独配置时兼容旧的本机 `model.json`。只保存密钥变量名，API 请求不跟随重定向。服务失败时不更换服务商，也不靠关键词补判。试分类可从标准输入传入文本，避免写入 shell 历史。
- SQLite 库 `~/.askmirror/events.sqlite3` 保存自增编号、带时区的时间、来源、标签、判断方式或失败原因、是否有上文。去重另存由消息标识或会话与时间等元数据计算的摘要，实时钩子还会按记录编号生成会话匹配标记。不会保存原文、模型回复、会话 ID、项目路径或原文哈希。按提交时的本地日期统计，可用 `ASKMIRROR_HOME` 指定专用目录。
- 实时报告由本机服务提供，只监听 127.0.0.1，页面通过随机凭据读取数据。请勿分享实时页面地址。打开期间页面会自动更新；浏览器关闭后长时间无访问的服务会退出，重新打开可执行 `askmirror report`。
- 离线 `report.html` 内嵌图形和字体，不请求外部资源。文件包含所有日期和来源的按日汇总，以及能从本机会话匹配到的消息原文和发送时间，筛选只影响显示。分享前请检查原文及敏感信息。`demo.html` 完全使用模拟数据。
- 默认合并 `~/.codex/hooks.json` 与 `~/.claude/settings.json`，支持 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。安装器会保留其他设置和钩子，按标准 JSON 重新排版，遇到无效 JSON、重复键或配置文件符号链接时停止。不会自动授予信任。
- 钩子默认以异步方式运行，静默退出，不向模型注入内容。统计的是客户端触发的文本提交，包括随后被取消、被拦截或请求失败的提交。重发会再计一次。自动化工具触发的同类事件也可能计入。图片单独发送、客户端未触发钩子、受管理策略限制、数据库写入失败等场景可能漏记。一次性命令如果立即退出，可能在异步钩子写入前就结束，导致漏记或停在“尚未完成”。常用短会话时可以执行 `askmirror install codex --wait` 或 `askmirror install claude --wait`。该客户端之后每次提交都会等分类结束，服务较慢时会增加等待时间。用 `--no-wait` 恢复异步，变更后重启客户端并检查钩子信任状态。
- 只覆盖支持该事件的本地客户端。远程主机、容器或 WSL 需要在实际运行客户端的环境里安装。参考 [Codex Hooks](https://developers.openai.com/codex/hooks/) 和 [Claude Code Hooks](https://code.claude.com/docs/en/hooks#userpromptsubmit)。

## 更新与卸载

更新发行包时，将新版首页安装命令中的 `uv tool install` 改为 `uv tool install --reinstall`，然后重新运行 `askmirror install`。如需同时补录历史，使用 `askmirror install both --history 30`。从 Git 更新时在终端运行以下命令。单文件用户只需下载新版本，再执行 `python3 askmirror.pyz install`。如只配置了一个客户端，更新时仍用相同目标。

```sh
uv tool install --reinstall git+https://github.com/YangSuoze/askmirror.git
askmirror install
```

先用 `askmirror uninstall` 移除两个客户端的钩子，重启客户端。支持指定 `codex` 或 `claude`。使用 uv 安装的用户随后可以运行 `uv tool uninstall askmirror`。卸载保留历史数据、模型配置和本地运行文件。重新安装时请用 `--dry-run` 查看将沿用的配置。确认所有钩子都已移除，且不再需要记录后，可自行删除 AskMirror 的专用目录以及另存的报告。

## 源码运行

```sh
python3 -m askmirror report --demo
python3 -m unittest discover -s tests -v
python3 build.py
python3 -m benchmarks.evaluate  # 需运行本机 Ollama 和默认模型
python3 -m benchmarks.evaluate --set holdout
```

代码采用 [MIT 许可](../LICENSE)。报告使用 [Newsreader](https://github.com/productiontype/Newsreader) 和 [Noto Serif SC](https://github.com/google/fonts/tree/main/ofl/notoserifsc) 字体子集，随包附 [SIL Open Font License](../askmirror/FONTS.txt)。欢迎提供已脱敏的误判示例和预期标签。
