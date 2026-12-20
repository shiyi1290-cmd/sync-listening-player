<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <a href="README.zh-CN.md">简体中文</a> &middot;
    <strong>日本語</strong> &middot;
    <a href="README.ko.md">한국어</a> &middot;
    <a href="README.fr.md">Français</a> &middot;
    <a href="README.de.md">Deutsch</a> &middot;
    <a href="README.es.md">Español</a> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    語学試験対策、ポッドキャスト、インタビュー、シャドーイングに使えるオフライン精聴プレーヤー。<br />
    手持ちの音声を取り込むだけで（原文なしでも利用可能）、同期字幕・ローカル翻訳・ブラインド聴取・問題演習を行えます。
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Windows x64 オフラインインストーラーをダウンロード（v1.0.3 &middot; 約 1.92 GB）</strong></a><br />
        <sub>CPU 実行環境＋量子化 Whisper・Qwen モデル同梱 &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10（2004 以降）/ Windows 11 x64 &middot; 空き容量 10 GB・メモリ 16 GB 推奨</sub><br />
        <sub><strong>画面表示：簡体字中国語</strong> &middot; 音声認識・翻訳は 8 言語対応（日 / 英 / 中 / 韓 / 仏 / 独 / 西 / 露）</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Android 版 APK をダウンロード (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0 以降 · UI は簡体字中国語 · オフラインで文字起こしと英語から簡体字中国語への翻訳</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">Android ガイド</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![駅のアナウンスを同期した対訳字幕と選択問題で練習する画面](player.png)

> **UI 言語について：** アプリの画面表示は**簡体字中国語**です。音声認識と翻訳は日本語・英語・中国語・韓国語・フランス語・ドイツ語・スペイン語・ロシア語の 8 言語に対応しています。以下では画面上の中国語ボタン名を併記しています。

## Windows 版クイックスタート

1. **インストール：** `SyncListeningPlayer-1.0.3-Windows-x64.exe` をダウンロードしてダブルクリックし、案内に沿ってインストールします。専用の CPU 実行環境、量子化した Whisper と Qwen モデル、文書リーダーを内蔵しており、必要に応じて WebView2 も自動導入されます。別途 Python の導入やモデル取得、API キーは不要です。
2. **音声を取り込む：** 初回起動時のライブラリは空です（第三者の音源や教材は含まれていません）。**导入音频**（音声の取り込み）をクリックし、音声ファイル（任意でプロジェクト）を選びます。
   - **原文がなくても利用可能：** 音声だけでも言語判定・文単位のタイムスタンプ生成・ローカル翻訳まで実行できます。
   - **原文や字幕がある場合：** テキスト文書または `SRT`/`VTT` を **完整原文**（原文）に指定します。言語の確信度が高い `SRT`/`VTT` は既存タイムスタンプを活かし、Whisper の再認識を省略します。自分の訳文を使う場合は **完整译文**（訳文）に追加すると自動翻訳を行わず原文に揃えます。
   - **翻訳設定：** ローカルモデルが検出されると、初回取り込み時は既定で **自动生成双语（本地翻译）**（ローカル翻訳で対訳生成）が選ばれます。文字起こしのみにしたい場合は **仅原文和时间轴**（原文とタイムスタンプのみ）へ変更でき、外部 API を使う場合は **自定义在线翻译（OpenAI 兼容 API）** を選択します。
3. **精聴を始める：** **开始导入生成**（取り込み開始）をクリックします。生成後は任意の文をクリックするとその先頭から再生されます。手動でスクロールしても、8 秒間操作がなければ再生中の文へ自動で戻ります（**回到当前句** ですぐ戻ることも可能）。

### 対応形式

| 項目 | 上限 | 対応形式 |
| --- | --- | --- |
| 音声 | 最大 250 MB | `MP3`、`M4A`、`WAV`、`FLAC`、`OGG`、`AAC`、`MP4`、`WebM`、`Opus` |
| 原文 / 訳文 | 各 20 MB まで | `TXT`、`DOCX`、`DOC`、テキスト選択可能な `PDF`（最大 300 ページ）、`SRT`、`VTT` |
| 問題・解説 | 最大 20 MB（または貼り付け） | `TXT`、`Markdown (.md)`、`JSON`、`DOCX`、`DOC`、テキスト選択可能な `PDF` |

スキャンした PDF は事前に OCR 処理を行ってください。

### プライバシーとオフライン処理

ローカルモードはすべて端末内（Windows デスクトップ画面またはローカルブラウザー）で完結し、音声とテキストを外部へ送信しません。**自定义在线翻译（OpenAI 兼容 API）** を明示的に選んだ場合のみ、翻訳対象のテキストが設定先のサービスへ送信されます。自動認識・翻訳に含まれる人名や専門用語は原文と照らし合わせて確認してください。

## 主な機能

v1.0.3 では、一部の行だけに訳がある字幕の読み込み、再生位置の保存、最後の文のリピート、A–B 区間外の根拠文への移動を修正しました。中断したインポートの処理、繰り返し発話の認識、短文の文脈に応じた翻訳も改善しました。

- **初回取り込みでローカル翻訳を既定化：** ローカル翻訳モデルが利用可能な場合、初回取り込み時に **自动生成双语（本地翻译）** を自動選択します。モデルが見つからない場合は **仅原文和时间轴** にフォールバックします。
- **未翻訳の文だけをローカル補完：** 取り込み済みトラックに訳文が空の文がある場合、対訳表示のツールバーにある **本地补译** から欠けている文だけを補完でき、既存の訳文・タイムスタンプ・問題はそのまま保持されます。
- **一文ごとの一時停止（`逐句暂停`）：** 1 文の再生が終わるたびに自動で一時停止するため、シャドーイングやディクテーションに便利です。`Space` で次の文へ進みます。
- **ブラインド聴取モードの改善（`盲听`）：** 字幕を隠した状態でカードをクリックしてもテキストが開かず音声のみを再生します。確認したい文だけカード右上の目のアイコンで表示・非表示を切り替えられます。
- **高信頼 SRT / VTT の再認識スキップ：** 言語特徴が明確な `SRT`/`VTT` 字幕は Whisper による再文字起こしを省き、実際の音声境界に合わせて時刻を微調整します（対訳字幕の自動分割にも対応）。
- **長文アライメント：** 長いテキスト（`TXT`・`DOCX`・`DOC`・テキスト `PDF`）をトークン列の照合によって音声タイムスタンプへ正確に整列し、元の文章表現を保ちます。
- **原文なしでもすぐに練習：** 音声ファイル単体でも文字起こし・文同期・ローカル翻訳に対応します。

## 問題と解説で練習する

取り込み時に問題を 1 セット添付するか、既存トラックのツールバーで **+ 上传题目/解析**（問題・解説を追加）をクリックします（パネル内の **更新题目** から差し替え・削除が可能）。問題番号と選択肢記号を残してください。正解・時刻（または引用句）・解説は省略できます。下の英語ラベルはそのまま認識されます。

```text
1. 列車は何番線から出発しますか。
A) 2 番線
B) 4 番線
Answer: B
Location: 00:10
Explanation: 発車ホームが 2 番線から 4 番線に変更されました。
```

`Location` には録音内の時刻または該当する文を指定します。**核对答案**（採点）は正解が設定された問題のみ採点し、**跳到定位句**（根拠の文へ移動）で該当箇所を再生します。問題がないトラックでは右側の問題パネルは自動で隠れます。

## ショートカットとライブラリ管理

| キー | 操作 |
| --- | --- |
| `Space` · `E` | 再生 / 一時停止（**逐句暂停** 中は次の文へ） · 現在の文を再生 |
| `↑` / `↓` または `K` / `J` | 前の文 / 次の文 |
| `←` / `→` | 5 秒戻す / 5 秒進める |
| `[` / `]` | 再生速度を下げる / 上げる（`0.75x` – `1.5x`） |
| `R` | 一文ループ（**单句循环**）の切り替え |
| `A` / `B` · `Esc` | A–B 区間の始点 / 終点を設定 · ループと検索を解除 |
| `1`–`4` | 対訳（**双语**）/ 原文のみ / 訳文のみ / ブラインド（**盲听**） |
| `/` · `?` | 字幕内を検索 · ショートカット一覧を表示 / 閉じる |

- **お気に入り反復：** 聞き取りにくい文に星を付け、**只看收藏**（お気に入りのみ）と **循环收藏句**（お気に入りを連続ループ）で集中練習できます。
- **プロジェクト整理と書き出し：** **新建项目**（新規プロジェクト）や **管理曲库**（ライブラリ管理）で分類・一括移動・削除を行えます。プロジェクトを削除すると中のトラックは未分類へ移動します。トラックを削除するとライブラリ内の音声コピーと字幕も消えるため、残したい場合は先に **.srt** から対訳字幕を保存してください。

## よくある質問とデータ保存先

- **ライブラリはどこに保存されますか？** Windows インストール版の既定保存先は `%LOCALAPPDATA%\Programs\SyncListeningPlayer`、ソース版は `listening_player/` です。アンインストールしてもライブラリと設定は残りますが、念のため `uploads/`、`data/`、`subtitles/`、`library_projects.json` のバックアップをおすすめします。星印・解答・再生位置はデスクトップアプリまたはブラウザーのプロファイルに保存されます。
- **SRT / VTT を指定したのに Whisper が動くことがあります。** 字幕が非常に短い場合や言語自動判定で確信が持てない場合は、音声言語を手動で選択してください。タイムスタンプのない原文テキストは常に Whisper で位置合わせを行います。
- **試験の案内音声や解答待ちの無音を飛ばせますか？** **隐藏说明**（説明を隠す）で認識された案内文を非表示・自動スキップでき、**跳过答题停顿**（解答の空白をスキップ）で問題間の長い無音を飛ばせます。どちらも元の音声ファイルは変更しません。

## ソースからの実行・開発

Windows オフラインインストーラーをご利用の場合、このセクションは不要です。ソースから実行するには **Python 3.10 以上**が必要で、リポジトリにモデル重みや音声ファイルは含まれません。

<details>
<summary><strong>ソース版の起動、モデル取得、Windows デスクトップ版のビルドとテスト</strong></summary>

### 1. リポジトリの取得と仮想環境の作成

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows（コマンドプロンプト）:**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux（Bash または Zsh）:**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. 依存パッケージの導入とローカルサーバーの起動

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

既定では `http://127.0.0.1:8765` が開きます（ポートが使用中の場合は端末に表示された URL を開いてください）。終了は `Ctrl+C` です。字幕を持ち込む場合でも、取り込み用依存関係には PyTorch が含まれます。

### 3. ソース版用モデルのダウンロード

音声のみの取り込み、言語の自動検出、タイムスタンプなし原文の位置合わせには Whisper を一度ダウンロードします：

```sh
python listening_player/scripts/download_models.py --model whisper
```

ローカル翻訳も使う場合は Qwen を追加で取得し、取り込み時に **自动生成双语（本地翻译）** を選びます：

```sh
python listening_player/scripts/download_models.py --model qwen
```

既定の取得元は ModelScope です。Hugging Face を使う場合は末尾に `--source huggingface` を付けてください。モデルは `listening_player/models/` に保存されます。音声認識ワーカーに別の Python 環境を使う場合は `LISTENING_ASR_PYTHON` にその実行ファイルパスを指定します。

### 4. Windows デスクトップ版の起動・ビルド・テスト

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

`python listening_player/build_exe.py` で実行ファイルを生成できます。生成物は `listening_player/` 内の `web/` や `scripts/` と同じ場所に配置してください（音声取り込みには引き続き上記の Python 環境を使用します）。

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

スクリーンショットには自作の練習用原稿を使用しています。ソースコードは [MIT ライセンス](../LICENSE) で公開されています。Windows オフラインインストーラーに含まれるサードパーティ製ソフトウェアおよび同梱モデルのライセンスは [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt) を参照してください。
