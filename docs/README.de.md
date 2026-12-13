# Sync Listening Player – Hörverstehen Satz für Satz

[English](../README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Français](README.fr.md) · **Deutsch** · [Español](README.es.md) · [Русский](README.ru.md)

**[Offline-Installer für Windows 10/11 (x64) herunterladen · v1.0.0](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.0/SyncListeningPlayer-1.0.0-Windows-x64.exe)**

Benötigt wird Windows 10 ab Version 2004 oder Windows 11 (x64). Für die lokale Transkription und Übersetzung empfehlen wir 16 GB Arbeitsspeicher.

**Unter Windows:** Plane 10 GB freien Speicherplatz ein. Lade die einzelne EXE-Datei herunter, öffne sie mit einem Doppelklick und folge der Installationsanleitung. Beim ersten Start ist die Mediathek leer. Klicke auf **导入音频** (Audio importieren), um eine eigene Aufnahme hinzuzufügen.

Der Installer enthält die CPU-Laufzeitumgebung, die quantisierten Modelle Whisper und Qwen sowie die Komponenten zum Lesen von Dokumenten. Bei Bedarf installiert er WebView2. Für die lokale Transkription und Übersetzung brauchst du weder eine separate Python-Installation noch zusätzliche Modell-Downloads oder einen API-Schlüssel.

Übe mit eigenen Aufnahmen. Klicke auf einen Satz, um ihn noch einmal zu hören, oder blende beim ersten Hören den Text aus. Schwierige Stellen kannst du mit einem Stern markieren und später hintereinander abspielen. Der Player läuft lokal im Browser oder als Windows-Desktopanwendung.

**Sprachen für Transkription und Übersetzung:** Deutsch, Englisch, Chinesisch, Japanisch, Koreanisch, Französisch, Spanisch und Russisch. Die Oberfläche ist auf Chinesisch (Kurzzeichen). Die Anleitung nennt die Schaltflächen so, wie sie auf dem Bildschirm stehen.

![Bahnhofsdurchsage mit synchronen englischen und chinesischen Untertiteln und passenden Hörverstehensfragen](player.png)

## Die erste Aufnahme

1. Klicke auf **导入音频** (Audio importieren), wähle die Aufnahme und bei Bedarf ein Projekt aus.
2. Du hast bereits eine SRT- oder VTT-Datei? Füge sie unter **完整原文** (Transkript) hinzu, wähle die gesprochene Sprache manuell aus und lass die automatische Übersetzung ausgeschaltet. Der Player übernimmt die Zeitangaben. Dafür musst du kein Modell herunterladen.
3. Klicke auf **开始导入生成** (Import starten). Sobald die Untertitel erscheinen, kannst du jeden Satz anklicken. Nach manuellem Scrollen springt die Anzeige nach acht Sekunden ohne Eingabe zur aktuellen Stelle zurück.

| Eingabe | Unterstützte Formate |
| --- | --- |
| Aufnahme, bis 250 MB | MP3, M4A, WAV, FLAC, OGG, AAC, MP4, WebM, Opus |
| Transkript oder Übersetzung, jeweils bis 20 MB | TXT, DOCX, DOC, PDF mit markierbarem Text, SRT, VTT |
| Fragen, bis 20 MB | TXT, Markdown (.md), JSON, DOCX, DOC, PDF mit markierbarem Text |

PDF-Dateien dürfen bis zu 300 Seiten haben. Bei Scans ist vorher eine Texterkennung (OCR) nötig. Unter **完整译文** (Übersetzung) kannst du deine eigene Übersetzung einfügen. Sie wird anstelle einer maschinellen Übersetzung mit dem Original synchronisiert.

Für eine Übersetzung wähle die Zielsprache und **本地模型离线翻译** (Offline-Übersetzung). Möchtest du nur das Transkript, lass die Übersetzungseinstellung unverändert.

Im lokalen Modus bleiben Audio und Text auf deinem Rechner. Bei Verwendung einer OpenAI-kompatiblen Übersetzungs-API erhält der gewählte Anbieter den zu übersetzenden Text. Prüfe insbesondere Eigennamen und Fachbegriffe.

## Fragen hinzufügen

Füge beim Import einen Fragensatz hinzu oder wähle bei einer vorhandenen Aufnahme **上传题目/解析** (Fragen und Erklärungen hochladen). Nummeriere die Fragen und kennzeichne die Optionen mit Buchstaben. Lösung, Zeitangabe und Erklärung sind optional. Übernimm die englischen Feldnamen aus dem Beispiel.

```text
1. Von welchem Gleis fährt der Zug ab?
A) Von Gleis zwei.
B) Von Gleis vier.
Answer: B
Location: 00:10
Explanation: Der Zug fährt heute von Gleis vier statt von Gleis zwei ab.
```

Passe die Zeitangabe an deine Aufnahme an. **核对答案** wertet nur Fragen mit hinterlegter Lösung aus. **跳到定位句** spielt die passende Stelle erneut ab. Ohne Fragen bleibt die Seitenleiste für Aufgaben ausgeblendet.

## Wiedergabe und Mediathek

| Tasten | Funktion |
| --- | --- |
| `Leertaste` · `E` | Wiedergabe oder Pause · Aktuellen Satz wiederholen |
| `K` / `J` · `←` / `→` | Vorheriger / nächster Satz · Fünf Sekunden zurück / vor |
| `R` · `A` / `B` · `Esc` | Satz in Schleife abspielen · Anfang und Ende markieren · Bereich löschen |
| `[` / `]` · `1`–`4` | Tempo ändern · Beide Sprachen, Original, Übersetzung, Text ausblenden |
| `/` · `?` | Untertitel durchsuchen · Tastenkürzel anzeigen |

Unter **管理曲库** (Mediathek verwalten) verschiebst du Aufnahmen zwischen Projekten. Löschst du ein Projekt, bleiben die Aufnahmen ohne Zuordnung erhalten. Löschst du eine Aufnahme, werden die Audiokopie und die Untertitel aus der Mediathek entfernt. Lade die `.srt`-Datei vorher herunter, wenn du sie behalten willst.

## Häufige Fragen

- **Wo liegt meine Mediathek?** Der Standardordner der Windows-Installation ist `%LOCALAPPDATA%\Programs\SyncListeningPlayer`. Beim Start aus dem Quellcode ist es `listening_player/`. Die Deinstallation lässt Mediathek und Einstellungen bestehen. Sichere vorher trotzdem `uploads/`, `data/`, `subtitles/` und `library_projects.json`. Sterne, Antworten und Abspielpositionen liegen im Browser- oder App-Profil.
- **Warum wird trotz Untertiteln Whisper benötigt?** Wähle bei SRT oder VTT die Sprache manuell statt der automatischen Erkennung. Für die Synchronisierung von Text ohne Zeitangaben ist Whisper nötig.
- **Wie überspringe ich Prüfungsanweisungen?** **隐藏说明** blendet erkannte Anweisungen aus und überspringt sie beim Abspielen. **跳过答题停顿** überspringt erkannte Antwortpausen. Die Aufnahme bleibt unverändert.

## Nur für den Start aus dem Quellcode

Wenn du den Windows-Installer benutzt hast, kannst du diesen Abschnitt überspringen. Zum Ausführen des Quellcodes benötigst du Python 3.10 oder neuer. Das Quellcodearchiv enthält keine Modellgewichte oder Aufnahmen.

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

Erstelle und aktiviere eine virtuelle Umgebung. **Windows (Eingabeaufforderung, cmd):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash oder Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Installiere die Pakete für Dokumente und Audioimport und starte den lokalen Server:

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

Standardmäßig öffnet sich `http://127.0.0.1:8765` im Browser. Falls der Port belegt ist, verwende die Adresse aus dem Terminal. Mit `Strg+C` beendest du den Server. Auch mit eigenen Untertiteln benötigt der Audioimport die Audiopakete einschließlich PyTorch.

## Modelle für die Quellcodeversion herunterladen

Lade Whisper einmal herunter, wenn du nur eine Aufnahme hast, die Sprache automatisch erkennen lassen oder ein Transkript ohne Zeitangaben synchronisieren möchtest:

```sh
python listening_player/scripts/download_models.py --model whisper
```

Für die optionale Offline-Übersetzung lade zusätzlich Qwen herunter und wähle **本地模型离线翻译** (Lokale Übersetzung):

```sh
python listening_player/scripts/download_models.py --model qwen
```

Die Modelle kommen standardmäßig von ModelScope. Hänge `--source huggingface` an den jeweiligen Befehl an, um Hugging Face zu verwenden. Speicherort ist `listening_player/models/`. Läuft die Spracherkennung in einer anderen Python-Umgebung, setze `LISTENING_ASR_PYTHON` auf den Pfad zu deren Python-Interpreter.

## Windows-App aus dem Quellcode starten, erstellen und testen

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Erstelle die EXE mit `python listening_player/build_exe.py`. Die Datei muss in `listening_player/` neben den Ordnern `web/` und `scripts/` bleiben. Der Import verwendet weiterhin die oben eingerichtete Python-Umgebung.

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

Der Übungstext im Screenshot wurde für diese Demonstration geschrieben. Lizenz des Quellcodes: [MIT](../LICENSE).
