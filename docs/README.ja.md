# Sync Listening Player｜精聴プレーヤー

[English](../README.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md)

**[Windows 10/11（x64）用オフラインインストーラーをダウンロード · v1.0.0](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.0/SyncListeningPlayer-1.0.0-Windows-x64.exe)**

Windows 10（バージョン 2004 以降）または Windows 11 の x64 版が対象です。オフラインでの文字起こしと翻訳には 16 GB のメモリを推奨します。

**Windows でのインストール：** ディスクの空き容量を 10 GB 確保してください。ダウンロードするのは EXE ファイル 1 つだけです。ダブルクリックし、案内に従ってインストールします。初回はライブラリが空なので、**导入音频**（音声の取り込み）から手持ちの録音を追加してください。

CPU 用の実行環境、量子化した Whisper と Qwen のモデル、文書の読み取りに必要なコンポーネントが含まれています。WebView2 がなければ自動でインストールされます。ローカルでの文字起こしや翻訳に、別途 Python のインストール、モデルのダウンロード、API キーの入力は必要ありません。

手持ちの音声を、一文ずつ聞き取るためのプレーヤーです。字幕をクリックすると、その文の先頭から再生します。まずは字幕を隠して聞き、聞き取れなかった文に星を付けて、あとからまとめて繰り返せます。ブラウザーまたは Windows のデスクトップで動作します。

**音声認識・翻訳の対応言語：** 日本語、中国語、英語、韓国語、フランス語、ドイツ語、スペイン語、ロシア語。画面表示は簡体字中国語です。以下では実際のボタン名を併記します。

![駅のアナウンスを英中の対訳字幕と選択問題で練習する画面](player.png)

## 最初の練習

1. **导入音频**（音声の取り込み）をクリックし、音声ファイルを選びます。保存先のプロジェクトも指定できます。
2. SRT または VTT がある場合は **完整原文**（原文）に追加し、音声の言語を手動で選びます。自動翻訳をオフにすれば、字幕の時刻を使えるのでモデルのダウンロードは不要です。
3. **开始导入生成**（取り込み開始）をクリックします。字幕が表示されたら、聞きたい文をクリックしてください。手動でスクロールしても、8 秒間操作しないと再生中の文に戻ります。

| 入力 | 対応形式 |
| --- | --- |
| 音声、最大 250 MB | MP3、M4A、WAV、FLAC、OGG、AAC、MP4、WebM、Opus |
| 原文・訳文、各 20 MB まで | TXT、DOCX、DOC、テキストを選択できる PDF、SRT、VTT |
| 問題、最大 20 MB | TXT、Markdown（.md）、JSON、DOCX、DOC、テキストを選択できる PDF |

PDF は 300 ページまでです。スキャンした文書は先に OCR をかけてください。自分の訳を使う場合は **完整译文**（訳文）に追加すると、自動翻訳を行わず原文に合わせて表示します。

翻訳するには、翻訳先の言語と **本地模型离线翻译**（オフライン翻訳）を選びます。文字起こしだけなら、翻訳の設定は既定のままで構いません。

ローカルモードでは音声とテキストを端末内で処理します。OpenAI 互換の翻訳 API を選ぶと、翻訳するテキストが指定先に送信されます。人名や専門用語は原文と照らし合わせてください。

## 問題と解説を追加する

音声と一緒に問題を 1 セット取り込むか、既存の音声で **上传题目/解析**（問題・解説を追加）を選びます。問題番号と選択肢の記号は残してください。正解、時刻、解説は省略できます。下の英語のラベルはそのまま使えます。

```text
1. 列車は何番線から出発しますか。
A) 2 番線
B) 4 番線
Answer: B
Location: 00:10
Explanation: 発車ホームが 2 番線から 4 番線に変更されました。
```

時刻は使う音声に合わせてください。**核对答案** は正解が指定された問題だけを採点します。**跳到定位句** を押すと根拠の文を聞き直せます。問題がなければ、問題パネルは表示されません。

## 再生とライブラリ

| キー | 操作 |
| --- | --- |
| `Space` · `E` | 再生・一時停止 · 現在の文を聞き直す |
| `K` / `J` · `←` / `→` | 前の文 / 次の文 · 5 秒戻す / 進める |
| `R` · `A` / `B` · `Esc` | 一文を反復 · 区間の始点と終点を指定 · 区間を解除 |
| `[` / `]` · `1`～`4` | 速度を変更 · 対訳、原文のみ、訳文のみ、字幕を隠す |
| `/` · `?` | 字幕を検索 · ショートカットを表示 |

**管理曲库** で音声を別のプロジェクトに移せます。プロジェクトを削除すると音声は未分類に移ります。音声そのものを削除すると、ライブラリ内のコピーと字幕も削除されます。対訳字幕を残すには先に `.srt` をダウンロードしてください。

## よくある質問

- **ライブラリの保存先はどこですか？** Windows 版の既定の保存先は `%LOCALAPPDATA%\Programs\SyncListeningPlayer`、ソースから実行する場合は `listening_player/` です。アンインストール後もライブラリと設定は残りますが、事前に `uploads/`、`data/`、`subtitles/`、`library_projects.json` をバックアップしてください。星印、解答、再生位置はブラウザーまたはデスクトップアプリのプロファイルに保存されます。
- **字幕があるのに Whisper を求められます。** SRT・VTT の場合は音声の言語を手動で選んでください。時刻のない原稿の同期には Whisper が必要です。
- **試験の説明を飛ばしたいです。** **隐藏说明** は説明と判定された部分の表示と音声を、**跳过答题停顿** は検出した解答待ちの無音区間をスキップします。録音自体は変更しません。

## ソースコードから実行する場合のみ

Windows 用インストーラーを使った方は、ここから先の手順は不要です。ソースコードから実行するには Python 3.10 以上が必要です。ソースのアーカイブにモデルの重みや音声は含まれていません。

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

仮想環境を作成し、有効にします。**Windows（コマンドプロンプト）：**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux（Bash または Zsh）：**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

文書の読み取りと音声の取り込みに必要なパッケージをインストールし、ローカルサーバーを起動します。

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

通常はブラウザーで `http://127.0.0.1:8765` が開きます。ポートが使用中の場合は端末に表示されたアドレスを開いてください。停止するには `Ctrl+C` を押します。字幕を用意した場合も、音声の取り込みには PyTorch を含む依存パッケージが必要です。

## ソース版のモデルをダウンロードする

音声だけを取り込む場合、言語を自動判定する場合、時刻のない原稿を音声に合わせる場合は、最初に Whisper をダウンロードします。

```sh
python listening_player/scripts/download_models.py --model whisper
```

オフライン翻訳を使う場合は Qwen もダウンロードし、**本地模型离线翻译**（ローカルモデルで翻訳）を選びます。

```sh
python listening_player/scripts/download_models.py --model qwen
```

ダウンロード元は既定で ModelScope です。各コマンドの末尾に `--source huggingface` を付けると Hugging Face に切り替わります。保存先は `listening_player/models/` です。別の Python 環境で認識を実行する場合は、環境変数 `LISTENING_ASR_PYTHON` にその Python 実行ファイルのパスを設定します。

## ソースから Windows 版を起動・ビルド・テストする

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

ビルドには `python listening_player/build_exe.py` を実行します。EXE は `listening_player/` に置き、`web/` と `scripts/` も残してください。音声の取り込みには引き続き Python 環境を使用します。

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

画面例にはオリジナルの練習用原稿を使用しています。ソースコードのライセンス：[MIT](../LICENSE)。
