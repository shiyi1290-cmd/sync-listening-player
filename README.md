<div align="center">
  <img src="docs/banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <strong>English</strong> &middot;
    <a href="docs/README.zh-CN.md">简体中文</a> &middot;
    <a href="docs/README.ja.md">日本語</a> &middot;
    <a href="docs/README.ko.md">한국어</a> &middot;
    <a href="docs/README.fr.md">Français</a> &middot;
    <a href="docs/README.de.md">Deutsch</a> &middot;
    <a href="docs/README.es.md">Español</a> &middot;
    <a href="docs/README.ru.md">Русский</a>
  </p>

  <p>
    Practice listening offline, one sentence at a time.<br />
    Turn a podcast, interview, or practice recording into bilingual subtitles. Replay difficult lines, listen with the text hidden, or add your own quiz.
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Download Windows x64 Offline Installer (v1.0.3 &middot; ~1.92 GB)</strong></a><br />
        <sub>Self-contained CPU runtime + quantized Whisper &amp; Qwen models &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10 (2004+) / Windows 11 x64 &middot; 10 GB free disk &amp; 16 GB RAM recommended</sub><br />
        <sub><strong>Simplified Chinese UI</strong> &middot; Transcription &amp; translation in 8 languages (EN, ZH, JA, KO, FR, DE, ES, RU)</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Download Android APK (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0+ · Simplified Chinese UI · Offline transcription and English → Simplified Chinese translation</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="android/README.md">Android guide</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![A station announcement with synchronized English and Chinese subtitles and a listening quiz](docs/player.png)

> **Windows interface note:** The application UI is in **Simplified Chinese**. Windows transcription and translation support English, Chinese, Japanese, Korean, French, German, Spanish, and Russian. This guide includes the exact Chinese button labels so you can find every control easily.

## Windows quick start

1. **Install:** Download `SyncListeningPlayer-1.0.3-Windows-x64.exe`, double-click it, and follow the setup wizard. It bundles a private CPU runtime, quantized Whisper and Qwen models, and document readers, and installs WebView2 if needed—no separate Python setup, model downloads, or API key required.
2. **Import your audio:** The library starts empty (no third-party recordings are bundled). Click **导入音频** (Import audio), pick an audio file, and optionally assign it to a project.
   - **Audio only (no transcript needed):** The player detects the language, transcribes the recording, and aligns each sentence with the audio. Choose a different target language for translation.
   - **Have a transcript or subtitles?** Drop a plain document or timed `SRT`/`VTT` into **完整原文** (Transcript). For SRT and VTT files, the player uses the supplied timestamps. If the language is clear from the text, it skips loading Whisper. Add your own translation under **完整译文** (Translation) to align your wording instead of machine translation.
   - **Translation mode:** When a local model is detected, first-time import defaults to **自动生成双语（本地翻译）** (Local bilingual translation). Switch to **仅原文和时间轴** (Transcript & timestamps only) if you do not need translation, or choose **自定义在线翻译（OpenAI 兼容 API）** to use an external API.
3. **Start practicing:** Click **开始导入生成** (Start import). Click any sentence to replay it from the start. If you scroll away manually, auto-follow resumes after 8 seconds of inactivity (or click **回到当前句**).

### Supported Formats

| Input | Limits | Supported Formats |
| --- | --- | --- |
| Audio | Up to 250 MB | `MP3`, `M4A`, `WAV`, `FLAC`, `OGG`, `AAC`, `MP4`, `WebM`, `Opus` |
| Transcript / Translation | Up to 20 MB each | `TXT`, `DOCX`, `DOC`, text-based `PDF` (up to 300 pages), `SRT`, `VTT` |
| Questions & Explanations | Up to 20 MB (or paste text) | `TXT`, `Markdown (.md)`, `JSON`, `DOCX`, `DOC`, text-based `PDF` |

Run OCR on scanned PDFs before importing.

### Privacy & Offline Processing

Local mode runs entirely on your computer (desktop window or local browser) and keeps recordings and text offline. Text is sent over the network only if you explicitly select **自定义在线翻译（OpenAI 兼容 API）** and configure a provider. Always double-check names and technical terms in automated transcription or translation.

## Listening features

Version 1.0.3 fixes partial bilingual subtitles, lost playback positions, last-sentence looping and jumps outside A–B. It also improves import recovery, repeated speech recognition and context for short translations.

- **Local translation by default on first import:** Automatically selects **自动生成双语（本地翻译）** whenever a local translation model is ready, falling back to **仅原文和时间轴** if none is available.
- **Fill missing translations only:** On imported tracks with untranslated lines, click **本地补译** in bilingual mode to translate only the missing sentences locally while preserving existing translations, timestamps, and questions.
- **Sentence-by-sentence pause (`逐句暂停`):** Automatically pauses after each sentence finishes—ideal for shadowing, dictation, and intensive review. Press `Space` to continue to the next sentence.
- **Refined blind-listening mode (`盲听`):** Hides subtitles so you listen first; clicking a masked card replays its audio without revealing the text. Use the eye button on a card to reveal or re-hide that sentence.
- **Faster timed-subtitle imports:** High-confidence `SRT`/`VTT` files skip redundant Whisper recognition, calibrate against actual speech boundaries, and split bilingual cues automatically.
- **Long-text alignment:** Sequence-based token alignment maps long plain-text scripts (`TXT`, `DOCX`, `DOC`, text `PDF`) onto speech timestamps without altering your original wording.
- **Works without a transcript:** Pure audio recordings still generate sentence-synced transcripts and optional local translations.

## Practice with Questions

Attach a question set during import, or click **+ 上传题目/解析** (Add questions/explanations) on an existing track (use **更新题目** inside the panel to update or clear). Keep question numbers and option letters; the answer, location/timestamp, and explanation are optional.

```text
1. Where will the train leave from?
A) Platform two.
B) Platform four.
Answer: B
Location: 00:10
Explanation: The platform changed from two to four.
```

Set `Location` to a timestamp or a matching quote from your recording. **核对答案** (Check answers) grades only questions that include a reference answer, and **跳到定位句** (Jump to evidence) replays the linked sentence. When a track has no questions, the right panel stays hidden automatically.

## Shortcuts & Library Management

| Keys | Action |
| --- | --- |
| `Space` · `E` | Play / pause (or next sentence in **逐句暂停**) · Replay current sentence |
| `↑` / `↓` or `K` / `J` | Previous / next sentence |
| `←` / `→` | Seek back / forward 5 seconds |
| `[` / `]` | Decrease / increase speed (`0.75x` – `1.5x`) |
| `R` | Toggle single-sentence loop (**单句循环**) |
| `A` / `B` · `Esc` | Set A–B loop start / end · Clear loop & search |
| `1`–`4` | Bilingual (**双语**) / Original / Translation / Blind mode (**盲听**) |
| `/` · `?` | Search transcript · Show / hide keyboard shortcuts |

- **Favorites & focused review:** Star difficult lines, then use **只看收藏** (Starred only) and **循环收藏句** (Loop starred) to drill only those sentences.
- **Projects & export:** Use **新建项目** (New project) and **管理曲库** (Manage library) to organize, batch-move, or delete tracks. Deleting a project moves its tracks to Uncategorized; deleting a track removes its library copy and subtitles—click **.srt** to export bilingual subtitles first if you want to keep them.

## FAQ & Data Storage

- **Where is my library stored?** By default, the Windows installer stores data under `%LOCALAPPDATA%\Programs\SyncListeningPlayer`; running from source uses `listening_player/`. Uninstalling preserves your library and settings, though backing up `uploads/`, `data/`, `subtitles/`, and `library_projects.json` is recommended. Stars, quiz answers, and playback positions are stored in the desktop/browser profile.
- **Why did an SRT/VTT import still load Whisper?** If the subtitle text is very short or has ambiguous language signals while language is set to auto-detect, select the spoken language explicitly. Plain transcripts without timestamps always require Whisper for alignment.
- **How do I skip exam directions and long answer pauses?** Toggle **隐藏说明** (Hide directions) to hide and skip recognized instructions, and **跳过答题停顿** (Skip answer pauses) to jump over detected pauses between questions. Neither option modifies your audio file.

## Source Installation & Development

Skip this section if you use the Windows offline installer. Running from source requires **Python 3.10+**, and the source repository does not include model weights or audio files.

<details>
<summary><strong>Run from source, download models, build Windows desktop app, and run tests</strong></summary>

### 1. Clone and set up a virtual environment

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows (Command Prompt):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash or Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies and launch the local server

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

The player opens at `http://127.0.0.1:8765` by default (if busy, use the URL printed in the terminal). Press `Ctrl+C` to stop. The full environment includes PyTorch. Importing timed subtitles with a specified language and translation turned off skips loading it.

### 3. Download local models (source version)

Download Whisper for audio-only imports, alignment of untimed text, or language detection when timed subtitles are ambiguous:

```sh
python listening_player/scripts/download_models.py --model whisper
```

For optional offline translation, also download Qwen and choose **自动生成双语（本地翻译）**:

```sh
python listening_player/scripts/download_models.py --model qwen
```

The downloader uses ModelScope by default; append `--source huggingface` to fetch from Hugging Face. Models are saved in `listening_player/models/`. If your ASR worker runs in a separate Python environment, point `LISTENING_ASR_PYTHON` to its Python executable.

### 4. Windows desktop app, packaging & tests

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Build the desktop executable with `python listening_player/build_exe.py` and keep it inside `listening_player/` alongside `web/` and `scripts/` (audio imports still use the Python environment above).

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

The screenshot uses an original practice script. Source code is released under the [MIT License](LICENSE). Third-party software and bundled model licenses for the Windows offline installer are listed in [THIRD_PARTY_NOTICES.txt](packaging/windows/notices/THIRD_PARTY_NOTICES.txt).
