<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <strong>简体中文</strong> &middot;
    <a href="README.ja.md">日本語</a> &middot;
    <a href="README.ko.md">한국어</a> &middot;
    <a href="README.fr.md">Français</a> &middot;
    <a href="README.de.md">Deutsch</a> &middot;
    <a href="README.es.md">Español</a> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    把播客、访谈或听力真题变成逐句练习。<br />
    导入录音就能生成双语字幕，点一句听一句。也可以隐藏字幕盲听，或导入题目边听边练。
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>下载 Windows x64 离线完整安装包（v1.0.3 &middot; 约 1.92 GB）</strong></a><br />
        <sub>内置独立 CPU 运行环境 + 量化版 Whisper 与 Qwen 模型 &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt 校验</a></sub><br />
        <sub>支持 Windows 10（2004+）/ Windows 11 x64 &middot; 建议预留 10 GB 磁盘空间，配备 16 GB 内存</sub><br />
        <sub><strong>简体中文界面</strong> &middot; 支持 8 种语言的转写与翻译（中 / 英 / 日 / 韩 / 法 / 德 / 西 / 俄）</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>下载安卓安装包 (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0 及以上 · 简体中文界面 · 离线语音识别和英译中 · 首次安装为空曲库</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">安卓使用说明</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![车站广播精听示例：左侧是曲库与项目，中间是同步双语字幕与控制栏，右侧是配套题目与解析](player.png)

## Windows 快速开始

1. **安装运行：** 下载 `SyncListeningPlayer-1.0.3-Windows-x64.exe`，双击按提示安装即可。安装包已内置独立 CPU 运行环境、量化版 Whisper（语音识别）与 Qwen（离线翻译）模型及文档解析组件，缺少 WebView2 时会自动安装；使用本地识别与翻译无需另装 Python、单独下载模型或填写 API Key。
2. **导入音频：** 首次启动曲库为空（安装包不附带任何第三方录音或题库）。点击左上角 **导入音频**，选择音频文件，并可指定存放项目：
   - **只有音频：** 播放器会自动识别语种，生成带时间轴的原文。选择与原文不同的目标语种即可生成译文。
   - **已有原文或字幕：** 将纯文本、Word、PDF 或 `SRT`/`VTT` 拖入 **完整原文**。语种信号明确的 `SRT`/`VTT` 会直接复用时间轴并跳过重复语音识别；如有现成译文，放入 **完整译文** 即可直接对齐，跳过自动翻译。
   - **翻译方式：** 检测到本地翻译模型可用时，首次导入默认选用 **自动生成双语（本地翻译）**；若只需单语字幕，可切换为 **仅原文和时间轴**；也可按需选择 **自定义在线翻译（OpenAI 兼容 API）**。
3. **开始精听：** 点击 **开始导入生成**。生成后点击任意句子即可重播；手动翻看其他位置时，停止操作 8 秒会自动回到当前播放句（也可点击 **回到当前句** 立即返回）。

### 支持格式

| 导入内容 | 大小限制 | 支持格式 |
| --- | --- | --- |
| 音频 | 最大 250 MB | `MP3`、`M4A`、`WAV`、`FLAC`、`OGG`、`AAC`、`MP4`、`WebM`、`Opus` |
| 原文 / 译文 | 每份最大 20 MB | `TXT`、`DOCX`、`DOC`、文字版 `PDF`（最多 300 页）、`SRT`、`VTT` |
| 题目与解析 | 最大 20 MB（或直接粘贴） | `TXT`、`Markdown (.md)`、`JSON`、`DOCX`、`DOC`、文字版 `PDF` |

扫描版 PDF 请先进行文字识别（OCR）再导入。

### 隐私与离线说明

软件在本机运行（Windows 桌面窗口或本地浏览器）。本地模式下，音频与文本全程留在你的电脑中，不会上传；仅当你主动选择 **自定义在线翻译（OpenAI 兼容 API）** 并填写配置时，待翻译文本才会发送给你指定的服务商。机器转写与翻译中的人名和专业术语建议对照原文复核。

## 精听功能

v1.0.3 修复了部分双语字幕错位、切换曲目后进度丢失、末句循环停止和 A–B 干扰题目定位的问题。改进了导入任务恢复、重复语句识别和短句的上下文翻译。

- **首次导入默认本地翻译：** 检测到可用本地模型时，首次导入默认开启 **自动生成双语（本地翻译）**；若未检测到可用模型，则自动回退为 **仅原文和时间轴**。
- **只补缺译句：** 自定义曲目若存在未译出的句子，在双语模式下点击工具栏的 **本地补译** 按钮，仅用本地模型补齐空白译文，保留已有译文、时间轴与题目。
- **逐句暂停：** 每句结束后停下来，留出时间跟读或听写。按空格键继续下一句。
- **盲听：** 点击句子只重播音频，不显示文字。点右上角的眼睛图标查看原文，再点一次就能隐藏。
- **加快字幕导入：** 如果能从 SRT 或 VTT 字幕判断语种，就不再加载 Whisper。播放器会拆分双语字幕，并根据实际发音微调时间轴。
- **长文对齐：** 导入较长的 TXT、Word 或文字版 PDF 时，播放器会用识别结果定位每句话，保留你提供的原文。
- **节省磁盘空间：** 安装时会在支持的系统上尝试无损压缩模型文件。两款模型仍可离线使用。

## 配套题目与解析

导入音频时可一并附带一套题目，也可在已有曲目的工具栏点击 **+ 上传题目/解析** 添加（右侧面板中可点 **更新题目** 修改或清空）。保留题号和选项字母，答案、定位时间/原句和解析均可省略：

```text
1. 列车将从哪个站台发车？
A) 二号站台。
B) 四号站台。
答案：B
定位：00:10
解析：广播通知列车从二号站台改到四号站台发车。
```

定位可填时间戳或对应原句。**核对答案** 仅对附有参考答案的题目计分；**跳到定位句** 会直接跳转并重播依据句。未附带题目时，右侧 **题目面板** 自动隐藏。

## 快捷键与曲库管理

| 按键 | 功能 |
| --- | --- |
| `Space` · `E` | 播放 / 暂停（开启 **逐句暂停** 时继续下一句） · 重播当前句 |
| `↑` / `↓` 或 `K` / `J` | 上一句 / 下一句 |
| `←` / `→` | 后退 / 前进 5 秒 |
| `[` / `]` | 减速 / 加速（`0.75x` – `1.5x`） |
| `R` | 开启 / 关闭 **单句循环** |
| `A` / `B` · `Esc` | 设置 A-B 循环起点 / 终点 · 清除循环与搜索 |
| `1`–`4` | **双语** / 仅原文 / 仅译文 / **盲听** |
| `/` · `?` | 搜索当前页原文或译文 · 打开 / 关闭快捷键说明 |

- **收藏与重难点循环：** 点击句子右上角星标收藏难句，配合 **只看收藏** 与 **循环收藏句** 集中攻克。
- **项目管理与导出：** 使用 **新建项目** 与 **管理曲库** 分类整理、批量移动或删除曲目。删除项目只会把下属曲目移至“未分类”；删除曲目会移除曲库中的音频副本和字幕，如需保留双语字幕请先点击播放器中的 **.srt** 下载。

## 常见问题与数据位置

- **曲库数据保存在哪里？** Windows 安装版默认位于 `%LOCALAPPDATA%\Programs\SyncListeningPlayer`，源码版位于 `listening_player/`。卸载程序会保留个人曲库与配置，但仍建议提前备份 `uploads/`、`data/`、`subtitles/` 与 `library_projects.json`。收藏、作答记录与播放进度保存在桌面应用或浏览器用户配置中。
- **已有 SRT / VTT 为什么还会调用 Whisper？** 当字幕内容很短或语种特征不够明确且语种设为“自动检测”时，程序会调用 Whisper 确认语种；此时手动指定音频语种即可跳过。没有时间轴的纯文本原文始终需要 Whisper 进行语音对齐。
- **如何跳过考试说明和长停顿？** 开启 **隐藏说明** 可隐藏并自动跳过识别出的 Directions 等说明段；勾选 **跳过答题停顿** 可略过检测到的答题空白。两项功能均不改写原始音频文件。

## 源码运行与开发

使用 Windows 离线安装包的用户可直接跳过本节。从源码运行需要 **Python 3.10 及以上版本**，源码仓库不包含模型权重与音频素材。

<details>
<summary><strong>展开查看：源码安装、下载模型、构建桌面版与运行测试</strong></summary>

### 1. 克隆仓库并创建虚拟环境

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows（命令提示符 cmd）：**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux（Bash 或 Zsh）：**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. 安装依赖并启动本地服务

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

浏览器默认打开 `http://127.0.0.1:8765`（端口占用时以终端打印地址为准），按 `Ctrl+C` 停止服务。完整依赖包含 PyTorch，但导入带时间轴的字幕、手动指定语种并关闭翻译时，不会加载它。

### 3. 为源码版下载模型

只有音频、原文不带时间轴，或字幕语种不明确而需要自动检测时，需先下载 Whisper：

```sh
python listening_player/scripts/download_models.py --model whisper
```

需要本地离线翻译时，再下载 Qwen，并在导入时选择 **自动生成双语（本地翻译）**：

```sh
python listening_player/scripts/download_models.py --model qwen
```

脚本默认从 ModelScope 下载，在命令末尾追加 `--source huggingface` 可切换至 Hugging Face。模型保存在 `listening_player/models/`。若识别环境独立安装，可将环境变量 `LISTENING_ASR_PYTHON` 指向对应的 Python 可执行文件。

### 4. Windows 桌面版运行、打包与测试

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

执行 `python listening_player/build_exe.py` 可构建可执行文件；生成后请保留在 `listening_player/` 目录下，与 `web/`、`scripts/` 配套使用（音频导入仍依赖上述 Python 环境）。

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

示例截图使用自编练习材料。项目源码采用 [MIT 许可证](../LICENSE)。Windows 离线安装包所含第三方组件及量化模型权重许可说明见 [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt)。
