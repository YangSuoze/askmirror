## 问镜 · AskMirror

[下载示例报告 / Demo](https://github.com/YangSuoze/askmirror/releases/latest/download/demo.html) · [使用手册](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.md) · [English guide](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.en.md)

**只想先看看？** 下载 `demo.html` 并用浏览器打开。示例使用模拟数据，无需安装或注册。

**已安装 Python 3.9+**　下载下方的 `askmirror.pyz`，在下载目录运行以下命令。Windows 可将 `python3` 换成 `py -3`。

```sh
python3 askmirror.pyz report --demo
```

**开始记录**　安装并运行本机 Ollama 后，执行以下命令。把 `both` 换成 `codex` 或 `claude` 可以只配置一个客户端。

```sh
ollama pull qwen3:4b-instruct
python3 askmirror.pyz install both --provider ollama
```

重启客户端，检查并信任问镜的钩子。发一条消息后运行 `python3 askmirror.pyz recent` 核对记录，运行 `python3 askmirror.pyz report` 打开报告。

**使用 API**　[OpenAI、Anthropic 与兼容接口配置](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.md#使用-api)。API 模式会向指定服务发送消息原文，每条通常请求两次，意见不同时再请求一次，可能产生费用。默认不附上上一轮对话。

## Downloads

- **demo.html** opens an offline sample in your browser. No installation required.
- **askmirror.pyz** runs with Python 3.9+ on macOS, Linux and Windows. Try `python3 askmirror.pyz report --demo --lang en`. On Windows use `py -3`.
- **.whl** installs the `askmirror` command with uv or pipx. See [Quick start](https://github.com/YangSuoze/askmirror/blob/main/docs/README.en.md#quick-start).
- **SHA256SUMS** contains checksums for these three downloads.

Use local Ollama or opt into API classification. The API receives your prompt and may charge for two or three requests per submission. Review the [privacy settings](https://github.com/YangSuoze/askmirror/blob/main/docs/guide.en.md#privacy-and-limitations) before enabling a remote provider.
