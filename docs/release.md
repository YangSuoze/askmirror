# 发布新版本到 GitHub

当前默认仓库名是 `YangSuoze/askmirror`，默认许可证为 MIT。更换账号或项目名时，请同步调整中英文 README 和使用手册中的安装地址。

## 预览与验证

从本项目根目录执行以下命令。示例模式使用合成数据，不会注册用户钩子。

```sh
python3 -m unittest discover -s tests -v
python3 build.py
python3 dist/askmirror.pyz report --demo
python3 dist/askmirror.pyz install --dry-run
python3 dist/askmirror.pyz install codex --provider openai --dry-run
python3 dist/askmirror.pyz install claude --provider anthropic --dry-run
python3 dist/askmirror.pyz import --help
```

发布前请先启动 Ollama，运行 `ollama pull qwen3:4b-instruct` 和 `python3 -m benchmarks.evaluate` 核对真实模型表现。CI 使用模拟服务验证 API 协议和流程，不下载模型，也不需要真实密钥。若发布云端模型的准确率，请先按[评测说明](../benchmarks/README.md)单独实测并注明模型、日期及上下文选项。

## 更新手册截图

中英文 README 使用 `docs/cover.png` 和 `docs/cover-en.png`。手册中的报告截图分别为 `docs/preview.png` 和 `docs/preview-en.png`。修改报告样式后，用 `askmirror report --demo` 和 `askmirror report --demo --lang en` 生成预览。使用 1200 像素宽的浏览器视口，等字体与书页展开完成后截取整页。保持默认的全部来源和 7 天时段。公开截图只使用模拟数据。

## 发布安装包

在 Actions 中确认主分支测试通过。推送下面的版本标签会触发工作流，在测试通过后创建公开 Release，并附上 `askmirror.pyz`、通用 wheel、离线示例 `demo.html` 和校验文件 `SHA256SUMS`。

```sh
git tag v0.6.0
git push origin v0.6.0
```

如果工作流无权创建 Release，可在仓库 Releases 页面手动选择该标签并上传 `dist/askmirror.pyz`。工作流仅对版本标签请求写入权限。普通分支和拉取请求只运行测试。

发布后，可在全新环境用 README 的 Git 地址和 Release 两条路径分别安装，执行 `askmirror status`，确认客户端信任后发一条测试消息并用 `askmirror recent` 查看。后续发布时同步更新 `pyproject.toml`、`askmirror/__init__.py`、中英文 README 和手册中的 wheel 链接、`docs/download.md` 和版本标签。
