# Sync Listening Player

**English** · [简体中文](docs/README.zh-CN.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md) · [Français](docs/README.fr.md) · [Deutsch](docs/README.de.md) · [Español](docs/README.es.md) · [Русский](docs/README.ru.md)

**[Download the offline installer for Windows 10/11 (x64) · v1.0.0](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.0/SyncListeningPlayer-1.0.0-Windows-x64.exe)**

**Windows 10 (2004 or newer) / Windows 11, x64:** Allow 10 GB of free disk space. For offline transcription and translation, 16 GB of RAM is recommended. Download the single EXE, double-click it and follow the installer. Open the player and choose **导入音频** (Import audio) to add your own recording. The library starts empty.

The installer includes a CPU runtime, quantized Whisper and Qwen models, and document readers. It installs WebView2 if needed. Local transcription and translation need no separate Python installation, model downloads or API key.

Practice a recording one sentence at a time. Click a line to hear it again, hide the transcript for a listening pass, then loop the lines you starred. The player runs on your computer, in a browser or a Windows desktop window.

**Languages:** English, Chinese, Japanese, Korean, French, German, Spanish and Russian. These are the languages for audio and translation. The interface is in Simplified Chinese; the guides above include the Chinese button labels.

![A station announcement with synchronized English and Chinese subtitles and a listening quiz](docs/player.png)

## Try a recording

1. Click **导入音频** (Import audio). Choose an audio file and, optionally, a project.
2. Already have an SRT or VTT file? Add it under **完整原文** (Transcript), select the spoken language explicitly and keep automatic translation off. This path uses your timestamps and needs no model downloads.
3. Click **开始导入生成** (Start import). Once the transcript appears, click any sentence. After you scroll away, following resumes after eight seconds of inactivity.

| Input | Supported files |
| --- | --- |
| Audio, up to 250 MB | MP3, M4A, WAV, FLAC, OGG, AAC, MP4, WebM, Opus |
| Transcript or translation, up to 20 MB each | TXT, DOCX, DOC, text-based PDF, SRT, VTT |
| Questions, up to 20 MB | TXT, Markdown (.md), JSON, DOCX, DOC, text-based PDF |

PDFs are limited to 300 pages. Run OCR on scans first. Add a separate translation under **完整译文** to use your wording rather than machine translation.

For a local translation, select **本地模型离线翻译** (Offline translation) and choose the target language. For transcription only, leave the default translation setting unchanged.

Local mode keeps the recording and text on your machine. Selecting an OpenAI-compatible translation API sends the text to the provider you configure. Check names and technical terms in automated output.

## Practice with questions

Attach one question set during import, or choose **上传题目/解析** on an existing track. Keep the question numbers and option letters. The answer, timestamp and explanation are optional.

```text
1. Where will the train leave from?
A) Platform two.
B) Platform four.
Answer: B
Location: 00:10
Explanation: The platform changed from two to four.
```

Set the timestamp to a point in your recording. **核对答案** grades only questions with a supplied answer. **跳到定位句** replays the relevant line. Without questions the panel stays hidden.

## Playback and library

| Keys | Action |
| --- | --- |
| `Space` · `E` | Play or pause · Replay this sentence |
| `K` / `J` · `←` / `→` | Previous / next sentence · Back / forward five seconds |
| `R` · `A` / `B` · `Esc` | Loop a sentence · Mark a range · Clear the range |
| `[` / `]` · `1`–`4` | Change speed · Both languages, original, translation, hidden text |
| `/` · `?` | Search the transcript · Show shortcuts |

Use **管理曲库** to move recordings between projects. Deleting a project leaves its tracks uncategorized. Deleting a track removes its library copy and subtitles. Download the bilingual SRT from the player before deleting a track you want to keep.

## Troubleshooting

- **Where is my library?** The default Windows install folder is `%LOCALAPPDATA%\Programs\SyncListeningPlayer`. When running from source, use `listening_player/`. Uninstalling keeps your library and settings, but back up `uploads/`, `data/`, `subtitles/` and `library_projects.json` first. Stars, answers and playback positions are stored in the browser or desktop profile.
- **Import asks for Whisper even though I have subtitles.** Select the spoken language instead of automatic detection. A plain transcript still needs Whisper for alignment.
- **I want to skip exam instructions.** Enable **隐藏说明** to hide recognized instructions and skip their audio. **跳过答题停顿** skips detected pauses between questions. These switches do not change the recording.

## Running from source only

Skip this section if you used the Windows installer. To run the source code, use Python 3.10 or newer. The source archive does not include model weights or recordings.

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

Create a virtual environment and activate it. **Windows (Command Prompt):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash or Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Install the document readers and audio import dependencies, then start the local server:

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

The browser opens at `http://127.0.0.1:8765` by default. If the port is busy, use the address printed in the terminal. Stop the server with `Ctrl+C`. The import dependencies include PyTorch, even when you supply subtitles.

## Download models for the source version

For audio alone, automatic language detection or a transcript without timestamps, download Whisper once:

```sh
python listening_player/scripts/download_models.py --model whisper
```

For optional local translation, also download Qwen and select **本地模型离线翻译**:

```sh
python listening_player/scripts/download_models.py --model qwen
```

The downloader uses ModelScope by default. Append `--source huggingface` to either command to use Hugging Face. Models stay in `listening_player/models/`. If the worker uses another Python environment, set `LISTENING_ASR_PYTHON` to its Python executable.

## Build and test the Windows desktop app from source

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Build with `python listening_player/build_exe.py`. Keep the executable in `listening_player/` alongside `web/` and `scripts/`. Import still uses the Python environment above.

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

The screenshot uses an original practice script. Source code: [MIT](LICENSE).
