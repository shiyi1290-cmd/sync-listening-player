# 同步精听播放器

[English](../README.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md)

**[下载 Windows 10/11（x64）离线安装包 · v1.0.0](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.0/SyncListeningPlayer-1.0.0-Windows-x64.exe)**

**系统要求：** Windows 10（2004 或更高版本）或 Windows 11，64 位 x64。请预留 10 GB 磁盘空间，离线识别和翻译建议使用 16 GB 内存。只需下载这一个 EXE，双击并按提示安装。首次启动时曲库为空，点击 **导入音频** 添加自己的录音。

安装包已包含 CPU 运行环境、量化版 Whisper 和 Qwen 模型及文档读取组件，缺少 WebView2 时会自动安装。使用本地识别和翻译无需另装 Python、下载模型或填写 API Key。

用自己的录音练听力。点字幕就能重听某一句；想先听懂再看原文，可以切到盲听模式。碰到难句点一下星标，之后只循环这些句子。播放器在本机运行，可用浏览器打开，也可使用 Windows 桌面窗口。

**支持的语种：** 中文、英语、日语、韩语、法语、德语、西班牙语和俄语。语音识别与翻译可以分别选语言，软件界面为简体中文。

![车站广播精听示例：左侧是项目，中间是同步双语字幕，右侧是题目和解析](player.png)

## 第一次精听

1. 点左上角 **导入音频**，选一段录音，也可以指定存放项目。
2. 已有 SRT 或 VTT？把字幕放进 **完整原文**，手动选定音频语种，自动翻译保留“仅生成原文与时间轴”。这种方式直接用已有时间轴，无需下载模型。
3. 点 **开始导入生成**。字幕出现后，点击任意一句即可重听。手动翻看其他句子后，停止操作 8 秒会自动回到当前播放句。

| 导入内容 | 支持格式 |
| --- | --- |
| 音频，最大 250 MB | MP3、M4A、WAV、FLAC、OGG、AAC、MP4、WebM、Opus |
| 原文或译文，每份最大 20 MB | TXT、Word（DOCX、DOC）、文字版 PDF、SRT、VTT |
| 题目，每份最大 20 MB | TXT、Markdown（.md）、JSON、Word（DOCX、DOC）、文字版 PDF |

PDF 最多 300 页。扫描件请先做文字识别（OCR）。已有译文时，放入 **完整译文**，播放器会对齐你的译文，跳过自动翻译。

需要翻译时，选择目标语种和 **本地模型离线翻译**。如果只想生成原文与时间轴，保留默认选项即可。

本地模式在电脑上处理音频和文本。若选择兼容 OpenAI 的翻译 API，待翻译的文字会发送到你指定的服务商。人名和专业术语建议对照原文检查。

## 添加题目与解析

导入音频时可以附带一套题，也可以选中已有曲目后点 **上传题目/解析**。保留题号和选项字母，答案、定位时间和解析可以省略。

```text
1. 列车将从哪个站台发车？
A) 二号站台。
B) 四号站台。
答案：B
定位：00:10
解析：广播通知列车从二号站台改到四号站台发车。
```

把时间改成自己录音里的位置。**核对答案** 只统计附有参考答案的题目；**跳到定位句** 会重播相关原文。没有题目时，右侧题目面板自动收起。

## 播放与曲库

| 按键 | 功能 |
| --- | --- |
| `空格` · `E` | 播放或暂停 · 重听当前句 |
| `K` / `J` · `←` / `→` | 上一句 / 下一句 · 后退 / 前进 5 秒 |
| `R` · `A` / `B` · `Esc` | 单句循环 · 设置循环起点和终点 · 清除区间 |
| `[` / `]` · `1`–`4` | 调速 · 双语、仅原文、仅译文、盲听 |
| `/` · `?` | 搜索字幕 · 查看快捷键 |

在 **管理曲库** 中可批量移动曲目。删除项目只会把曲目移到“未分类”；删除曲目会移除曲库中的音频副本和字幕。想保留双语字幕，可先点播放器里的 `.srt` 下载。

## 常见问题

- **曲库保存在哪里？** Windows 安装版默认保存在 `%LOCALAPPDATA%\Programs\SyncListeningPlayer`，源码版保存在 `listening_player/`。卸载会保留个人曲库和配置，仍建议提前备份 `uploads/`、`data/`、`subtitles/` 和 `library_projects.json`。收藏、作答和进度保存在浏览器或桌面应用的用户配置中。
- **已有字幕，为什么还要 Whisper？** 使用 SRT 或 VTT 时请手动指定音频语种，不要选自动检测。没有时间轴的原文仍需 Whisper 对齐。
- **怎么跳过考试说明？** 打开 **隐藏说明**，播放器会隐藏并跳过识别出的说明段。**跳过答题停顿** 用于略过检测到的答题空白，两项都不会改写音频。

## 从源码运行（仅限源码版）

使用 Windows 安装包的用户可跳过以下全部步骤。运行源码需要 Python 3.10 或更高版本，源码压缩包不含模型权重或录音。

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

建一个虚拟环境并激活。**Windows 命令提示符（cmd）：**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux（Bash 或 Zsh）：**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

安装文档读取和音频导入依赖，启动本地服务：

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

浏览器默认打开 `http://127.0.0.1:8765`。如果端口已占用，以终端显示的地址为准。按 `Ctrl+C` 可停止服务。即使自带字幕，导入音频也需要安装包含 PyTorch 的音频依赖。

## 为源码版下载模型

只有音频、需要自动检测语种，或原文没有时间轴时，先下载一次 Whisper：

```sh
python listening_player/scripts/download_models.py --model whisper
```

需要离线翻译，再下载 Qwen，导入时选择 **本地模型离线翻译**：

```sh
python listening_player/scripts/download_models.py --model qwen
```

下载脚本默认使用 ModelScope。在命令末尾加 `--source huggingface` 可切换到 Hugging Face。模型保存在 `listening_player/models/`。若识别环境与播放器分开安装，把 `LISTENING_ASR_PYTHON` 设为识别环境的 Python 可执行文件路径。

## 从源码运行、打包和测试 Windows 桌面版

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

运行 `python listening_player/build_exe.py` 打包。生成的 EXE 请放在 `listening_player/` 下，与 `web/`、`scripts/` 目录一起使用。导入音频仍需要上面的 Python 环境。

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

截图使用自编听力材料。源码采用 [MIT](../LICENSE) 许可证。
